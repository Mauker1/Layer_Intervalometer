# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A UniFi Protect camera as where the webcam's pictures come from (0.7.4), against a pretend
console on loopback: the key sent as Protect asks, high quality first, the small picture when the
camera has no other, one ask per shot, and the key never handed back."""

from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest
from layer_intervalometer.network_camera import ConsoleCamera
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.protect_source import ProtectSource, chosen_protect_camera
from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.shot_spacing import TEST_SHOT
from layer_intervalometer.webcam_output import WebcamOutput
from layer_intervalometer.webcam_pictures import WebcamPictures
from protect_console_stand_in import (
    API,
    FAKE_KEY,
    FULL_HD_CAMERA,
    PICTURE,
    PICTURELESS_CAMERA,
    SMALL_ONLY_CAMERA,
    SMALL_PICTURE,
    protect_console,
)


def source_for(camera: ConsoleCamera | None, key: str = FAKE_KEY) -> ProtectSource:
    kept = NetworkCameraKey(None)
    if key:
        kept.save(key)
    return ProtectSource(kept, lambda: camera)


def test_a_picture_is_asked_once_in_high_quality_with_the_key_in_its_header() -> None:
    with protect_console() as (address, record):
        camera = ConsoleCamera(address, FULL_HD_CAMERA)
        assert source_for(camera).picture(camera) == PICTURE
    assert record.requests == [
        (f"{API}/cameras/{FULL_HD_CAMERA}/snapshot?highQuality=true", FAKE_KEY)
    ]


def test_a_camera_without_full_hd_gives_its_small_picture_and_is_remembered() -> None:
    # The G3 Instant on Protect 7.4.114 (2026-12-15): 400, "does not support full HD snapshot".
    with protect_console() as (address, record):
        camera = ConsoleCamera(address, SMALL_ONLY_CAMERA)
        source = source_for(camera)
        assert source.picture(camera) == SMALL_PICTURE
        assert source.picture(camera) == SMALL_PICTURE
        assert source.report()["small_only"] is True
    assert record.paths() == [
        f"{API}/cameras/{SMALL_ONLY_CAMERA}/snapshot?highQuality=true",
        f"{API}/cameras/{SMALL_ONLY_CAMERA}/snapshot",
        f"{API}/cameras/{SMALL_ONLY_CAMERA}/snapshot",
    ]


def test_a_wrong_key_an_unknown_camera_and_a_missing_key_each_say_why() -> None:
    with protect_console() as (address, record):
        known = ConsoleCamera(address, FULL_HD_CAMERA)
        assert source_for(known, "not-the-key").picture(known) == "protect-key-refused"
        unknown = ConsoleCamera(address, "6628ffff0000000000000009")
        assert source_for(unknown).picture(unknown) == "protect-http-404"
        asked_before = len(record.requests)
        assert source_for(known, key="").picture(known) == "protect-no-key"
        nameless = ConsoleCamera(address, "")
        assert source_for(nameless).picture(nameless) == "protect-no-camera"
        assert len(record.requests) == asked_before
        silent = ConsoleCamera("http://127.0.0.1:9", FULL_HD_CAMERA)
        assert source_for(silent).picture(silent) == "snapshot-unreachable"


def test_the_cameras_are_listed_by_id_and_name() -> None:
    with protect_console() as (address, _):
        listed = source_for(None).cameras(address, own_certificate=True)
    assert listed == [
        {"id": FULL_HD_CAMERA, "name": "Workshop"},
        {"id": SMALL_ONLY_CAMERA, "name": "Front door"},
    ]


def test_the_key_file_is_its_owners_alone_and_clear_forgets_it(tmp_path: Path) -> None:
    key_file = tmp_path / "var" / "network-camera-key"
    kept = NetworkCameraKey(key_file)
    kept.save(FAKE_KEY)
    assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
    assert NetworkCameraKey(key_file).read() == FAKE_KEY
    kept.clear()
    assert not key_file.exists() and not kept.is_set()


@pytest.mark.parametrize("posted", ["", "two words", "a\nline", 7, None, "k" * 513])
def test_a_key_that_is_not_one_word_is_refused_without_repeating_it(posted: object) -> None:
    with pytest.raises(BadRequestError) as refused:
        NetworkCameraKey(None).save(posted)
    assert not posted or str(posted) not in str(refused.value)


def test_the_page_is_told_whether_a_key_is_set_and_never_the_key(tmp_path: Path) -> None:
    with protect_console() as (address, _):
        camera = ConsoleCamera(address, FULL_HD_CAMERA)
        webcam = WebcamOutput(
            WebcamPictures(tmp_path / "webcam", free_space_floor=0), lambda: "", find_nodes=list
        )
        webcam.consoles = (source_for(camera),)
        assert webcam.available()
        _, fired = webcam.fire(1, TEST_SHOT)
        report = webcam.report()
    assert fired == ["webcam"] and webcam.last_result == "ok"
    assert report["last_source"] == "UniFi Protect"
    assert report["network_camera"] == {"chosen": True, "key_set": True, "small_only": False}
    assert report["last_size"] == [2688, 1512]
    assert FAKE_KEY not in json.dumps(report)


def test_the_settings_choose_a_protect_camera_only_when_its_kind_is_protect() -> None:
    assert chosen_protect_camera(IntervalometerSettings()) is None
    settings = IntervalometerSettings(
        network_camera_kind="protect",
        network_camera_address="https://192.0.2.1",
        network_camera_id=FULL_HD_CAMERA,
    )
    assert chosen_protect_camera(settings) == ConsoleCamera(
        "https://192.0.2.1", FULL_HD_CAMERA, own_certificate=True
    )


def test_a_camera_the_console_has_no_picture_of_is_missed_with_the_consoles_answer() -> None:
    # 2026-12-15: a third-party camera adopted into Protect, refused full HD, then 500
    # "Unexpected error" for its normal snapshot too.
    with protect_console() as (address, record):
        camera = ConsoleCamera(address, PICTURELESS_CAMERA)
        assert source_for(camera).picture(camera) == "protect-http-500"
    assert record.paths() == [
        f"{API}/cameras/{PICTURELESS_CAMERA}/snapshot?highQuality=true",
        f"{API}/cameras/{PICTURELESS_CAMERA}/snapshot",
    ]
