# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which camera is opened and how, against a pretend gphoto2 module."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from layer_intervalometer_usb import cli, gphoto_camera
from layer_intervalometer_usb.camera import CameraError
from pretend_gphoto import Config, GPhoto2Error, Widget, pretend_module

CANON_ON_USB = ("Canon EOS 40D", "usb:001,005")


def using(monkeypatch: pytest.MonkeyPatch, module: Any) -> Any:
    monkeypatch.setattr(gphoto_camera, "import_module", lambda name: module)
    return module


def test_no_camera_listed_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    using(monkeypatch, pretend_module([]))
    assert gphoto_camera.open_first_usb_camera() is None


def test_only_a_usb_port_is_ever_opened(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([("Some serial camera", "serial:/dev/ttyACM0")]))
    assert gphoto_camera.open_first_usb_camera() is None
    assert gphoto.opened == []


def test_the_first_usb_camera_is_opened_on_its_own_port(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(
        monkeypatch,
        pretend_module([("Serial thing", "serial:/dev/ttyS6"), CANON_ON_USB, ("Nikon", "usb:1,6")]),
    )
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    assert [(opened.model, opened.port) for opened in gphoto.opened] == [CANON_ON_USB]


def test_pictures_are_set_to_stay_on_the_card(monkeypatch: pytest.MonkeyPatch) -> None:
    target = Widget(["Internal RAM", "Memory card"], "Internal RAM")
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB], Config({"capturetarget": target})))
    gphoto_camera.open_first_usb_camera()
    assert target.value == "Memory card"
    assert gphoto.opened[0].config_written is not None


def test_a_camera_already_on_card_or_without_the_setting_is_left_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    on_card = Widget(["Internal RAM", "Memory card"], "Memory card")
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB], Config({"capturetarget": on_card})))
    gphoto_camera.open_first_usb_camera()
    assert gphoto.opened[0].config_written is None

    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    gphoto_camera.open_first_usb_camera()
    assert gphoto.opened[0].config_written is None


def test_a_failed_detection_is_a_camera_error_with_the_number(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gphoto = pretend_module([])

    def failing_detection() -> None:
        raise GPhoto2Error(-7)

    gphoto.Camera.autodetect = staticmethod(failing_detection)
    using(monkeypatch, gphoto)
    with pytest.raises(CameraError) as raised:
        gphoto_camera.open_first_usb_camera()
    assert raised.value.reason == "gphoto2-7"


def test_a_new_file_is_its_path_and_other_events_are_none(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    camera.trigger()
    assert gphoto.opened[0].triggered == 1
    file_path = SimpleNamespace(folder="/store_00020001/DCIM/100CANON", name="IMG_0001.JPG")
    gphoto.opened[0].events = [(9, None), (gphoto.GP_EVENT_FILE_ADDED, file_path)]
    assert camera.next_file_added(10) is None
    assert camera.next_file_added(10) == "/store_00020001/DCIM/100CANON/IMG_0001.JPG"
    assert camera.next_file_added(10) is None


def test_a_failed_trigger_is_a_camera_error(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None

    def failing_trigger() -> None:
        raise GPhoto2Error(-110)

    gphoto.opened[0].trigger_capture = failing_trigger
    with pytest.raises(CameraError) as raised:
        camera.trigger()
    assert raised.value.reason == "gphoto2-110"


def test_chdk_returns_one_captured_file_without_async_trigger(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    captures: list[int] = []

    def capture(camera: Any, capture_type: int) -> SimpleNamespace:
        captures.append(capture_type)
        return SimpleNamespace(folder="/DCIM", name="capture.jpg")

    monkeypatch.setattr(gphoto.Camera, "get_about", lambda camera: "PTP2 / CHDK driver\n")
    monkeypatch.setattr(gphoto.Camera, "capture", capture, raising=False)
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    assert camera.trigger() == "/DCIM/capture.jpg"
    assert captures == [gphoto.GP_CAPTURE_IMAGE]
    assert gphoto.opened[0].triggered == 0

    def failed_capture(camera: Any, capture_type: int) -> None:
        raise GPhoto2Error(-6)

    monkeypatch.setattr(gphoto.Camera, "capture", failed_capture)
    with pytest.raises(CameraError, match="gphoto2-6"):
        camera.trigger()
    assert gphoto.opened[0].triggered == 0


def test_service_gives_the_camera_child_a_private_chdk_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    profiles: list[Path] = []

    def inspect_profile(socket_path: str, camera: Any) -> int:
        assert camera.child_target.func is cli.serve_camera
        profile = Path(camera.child_target.keywords["profile"])
        profiles.append(profile)
        assert (profile / "gphoto/settings").read_bytes() == b"ptp2=chdk=on\n"
        return 0

    monkeypatch.setattr(cli, "serve", inspect_profile)
    monkeypatch.setattr(cli, "start_logging", lambda: None)
    assert cli.main([]) == 0
    assert len(profiles) == 1
    assert not profiles[0].exists()


def test_unsupported_driver_info_keeps_the_native_trigger(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))

    def unsupported(camera: Any) -> None:
        raise GPhoto2Error(gphoto.GP_ERROR_NOT_SUPPORTED)

    monkeypatch.setattr(gphoto.Camera, "get_about", unsupported)
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    assert camera.trigger() is None
    assert gphoto.opened[0].triggered == 1


def test_driver_probe_failure_survives_close_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    closed = []

    def failed_probe(camera: Any) -> None:
        raise GPhoto2Error(-110)

    def failed_close(camera: Any) -> None:
        closed.append(camera)
        raise GPhoto2Error(-53)

    monkeypatch.setattr(gphoto.Camera, "get_about", failed_probe)
    monkeypatch.setattr(gphoto.Camera, "exit", failed_close)
    with pytest.raises(CameraError) as raised:
        gphoto_camera.open_first_usb_camera()
    assert raised.value.reason == "gphoto2-110"
    assert closed == gphoto.opened


def test_a_camera_is_still_there_only_on_the_port_it_was_opened_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Switched off and on, a camera comes back with a new device number in its port (`dmesg` on a
    # tester's U1, 2026-12-09: 5, 6, 7 ... 19 for the same camera).
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None and camera.still_there()
    gphoto.Camera.detected = [("Canon EOS 40D", "usb:001,006")]
    assert not camera.still_there()
    gphoto.Camera.detected = []
    assert not camera.still_there()


def test_a_detection_that_fails_does_not_call_the_camera_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None

    def failing_detection(cls: Any) -> Any:
        raise GPhoto2Error(-7)

    monkeypatch.setattr(gphoto.Camera, "autodetect", classmethod(failing_detection))
    assert camera.still_there()


def test_a_file_is_read_whole_or_as_its_thumbnail(monkeypatch: pytest.MonkeyPatch) -> None:
    # 0.3.0: the latest picture for the page (his call, 2026-12-10).
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    gphoto.opened[0].files = {"/DCIM/100CANON/IMG_0001.JPG": (b"\xff\xd8whole", b"\xff\xd8small")}
    assert camera.fetch("/DCIM/100CANON/IMG_0001.JPG", whole=True) == b"\xff\xd8whole"
    assert camera.fetch("/DCIM/100CANON/IMG_0001.JPG", whole=False) == b"\xff\xd8small"


def test_a_file_too_large_to_hold_is_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    gphoto = using(monkeypatch, pretend_module([CANON_ON_USB]))
    camera = gphoto_camera.open_first_usb_camera()
    assert camera is not None
    huge = b"\xff\xd8" + bytes(gphoto_camera.LARGEST_PICTURE_BYTES)
    gphoto.opened[0].files = {"/DCIM/IMG_0002.JPG": (huge, b"\xff\xd8small")}
    with pytest.raises(CameraError, match="too-large"):
        camera.fetch("/DCIM/IMG_0002.JPG", whole=True)
