# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The USB camera companion, found and fired as one more box (DESIGN.md section 4.8)."""

from __future__ import annotations

import socket
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from box_on_a_pty import BOX_HELLO_ANSWER, BoxOnAPty, answer_as_a_box
from companion_on_a_socket import CompanionOnASocket, answer_as_the_companion
from layer_intervalometer import box_finder, box_protocol, box_shot, box_watch
from layer_intervalometer.box_watch import BoxWatch
from layer_intervalometer.output_choice import chosen_for
from layer_intervalometer.socket_line import COMPANION_SOCKET_PATH


@pytest.fixture(autouse=True)
def quick_greetings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        box_finder,
        "greet",
        lambda line: box_protocol.greet(line, reply_timeout_s=0.3, attempts=2, settle_s=0.0),
    )
    monkeypatch.setattr(
        box_watch,
        "fire",
        lambda line, shot_number, chosen=None: box_shot.fire(
            line, shot_number, chosen, reply_timeout_s=0.5
        ),
    )


@pytest.fixture
def companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket()
    yield pretend_companion
    pretend_companion.close()


def test_the_socket_path_is_the_one_the_companion_listens_on() -> None:
    assert COMPANION_SOCKET_PATH == "/tmp/layer-intervalometer-usb.sock"


def test_the_companion_is_found_when_no_box_is_plugged_in(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path)
    watch.look_once()
    box = watch.snapshot()["box"]
    assert box["state"] == "found"
    assert box["board"] == "usb-camera"
    assert box["outputs"] == ["usb"]
    assert box["port"] == companion.socket_path


def test_a_shot_fires_the_companion(tmp_path: Path, companion: CompanionOnASocket) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path)
    watch.look_once()
    assert watch.fire_test_shot() == {"outcome": "fired", "shot": 1, "outputs": {"usb": "ok"}}
    assert companion.heard[-1] == "fire 1"


def test_the_companions_report_carries_the_latest_shot_its_camera_took(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    # 0.6.3: the page holds the small picture it shows to it (a tester's report, 2026-12-13).
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path)
    watch.look_once()
    assert "last_shot" not in watch.snapshot()["usb_camera"]
    watch.fire_test_shot()
    watch.fire_test_shot()
    last_shot = watch.snapshot()["usb_camera"]["last_shot"]
    assert last_shot["shot"] == 2
    assert 0 <= last_shot["seconds_ago"] < 5


def test_a_shot_the_camera_did_not_take_is_not_the_latest(tmp_path: Path) -> None:
    def no_camera(request_line: str) -> str:
        if request_line.startswith("fire "):
            return f"fired {request_line.split()[1]} usb=no-camera"
        return answer_as_the_companion(request_line)

    cameraless = CompanionOnASocket(no_camera)
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", None, cameraless.socket_path)
        watch.look_once()
        watch.fire_test_shot()
        assert "last_shot" not in watch.snapshot()["usb_camera"]
    finally:
        cameraless.close()


def test_the_last_shot_is_said_in_whole_tenths_of_a_second() -> None:
    assert box_watch.last_shot_report((7, 100.0), 112.345) == {"shot": 7, "seconds_ago": 12.3}


def test_a_box_and_the_companion_are_both_kept_and_both_fired(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    # 0.4.0 (his calls, 2026-12-09): before, a box plugged in took the companion's place.
    box = BoxOnAPty()
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path, companion.socket_path)
        watch.look_once()
        snapshot = watch.snapshot()
        assert snapshot["box"]["board"] == "esp32-s3"
        assert snapshot["usb_camera"]["board"] == "usb-camera"
        assert watch.fire_test_shot() == {
            "outcome": "fired",
            "shot": 1,
            "outputs": {"bluetooth": "ok", "usb": "ok"},
        }
        assert box.heard[-1] == "fire 1"
        assert companion.heard[-1] == "fire 1"
    finally:
        box.close()


MICROPYTHON_BOARD = "usb-MicroPython_Board_in_FS_mode_00000000000000AA-if00"


def by_id_directory_with(tmp_path: Path, port_path: str | None = None) -> Path:
    """A by-id directory, empty or with one box candidate pointing at `port_path`."""
    directory = tmp_path / "by-id"
    directory.mkdir(exist_ok=True)
    if port_path is not None:
        (directory / MICROPYTHON_BOARD).symlink_to(port_path)
    return directory


def test_a_box_plugged_in_after_the_companion_fires_beside_it(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    by_id_directory = by_id_directory_with(tmp_path)
    watch = BoxWatch(by_id_directory, None, companion.socket_path)
    watch.look_once()
    assert watch.snapshot()["box"]["board"] == "usb-camera"
    box = BoxOnAPty()
    try:
        by_id_directory_with(tmp_path, box.port_path)
        watch.look_once()
        assert watch.snapshot()["box"]["board"] == "esp32-s3"
        assert watch.fire_test_shot()["outputs"] == {"bluetooth": "ok", "usb": "ok"}
        assert box.heard[-1] == "fire 1"
        assert companion.heard[-1] == "fire 1"
    finally:
        box.close()


def usb_switched_off(found: dict[str, Any]) -> list[str] | None:
    """The settings' choice with `usb` in `outputs_off`: nothing for the companion."""
    return chosen_for(found, ("usb",), ())


def test_with_usb_switched_off_only_the_box_fires(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    box = BoxOnAPty()
    try:
        watch = BoxWatch(
            tmp_path / "no-by-id-here", box.port_path, companion.socket_path, usb_switched_off
        )
        watch.look_once()
        assert watch.fire_test_shot()["outputs"] == {"bluetooth": "ok"}
        assert "fire 1" not in companion.heard
    finally:
        box.close()


def test_with_usb_switched_off_and_no_box_nothing_is_fired(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path, usb_switched_off)
    watch.look_once()
    assert watch.fire_test_shot() == {"outcome": "nothing-chosen"}
    assert not [line for line in companion.heard if line.startswith("fire")]


def test_a_box_that_does_not_answer_is_a_miss_of_its_outputs_alone(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    silent_on_fire = BoxOnAPty(
        lambda request_line: BOX_HELLO_ANSWER if request_line == "hello" else None
    )
    try:
        watch = BoxWatch(
            tmp_path / "no-by-id-here", silent_on_fire.port_path, companion.socket_path
        )
        watch.look_once()
        assert watch.fire_test_shot() == {
            "outcome": "fired",
            "shot": 1,
            "outputs": {"bluetooth": "no-answer", "usb": "ok"},
        }
        # The box is let go; the companion stays.
        assert watch.line is None and watch.companion_line is not None
    finally:
        silent_on_fire.close()


def test_the_box_and_the_camera_are_fired_at_once(tmp_path: Path) -> None:
    # Each answers after 0.3 s: one after the other would take 0.6 s.
    def slow_box(request_line: str) -> str | None:
        if request_line != "hello":
            time.sleep(0.3)
        return answer_as_a_box(request_line)

    def slow_companion(request_line: str) -> str:
        if request_line != "hello":
            time.sleep(0.3)
        return answer_as_the_companion(request_line)

    box = BoxOnAPty(slow_box)
    slow = CompanionOnASocket(slow_companion)
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path, slow.socket_path)
        watch.look_once()
        started = time.monotonic()
        assert watch.fire_test_shot()["outputs"] == {"bluetooth": "ok", "usb": "ok"}
        assert time.monotonic() - started < 0.55
    finally:
        box.close()
        slow.close()


def test_a_port_that_is_not_a_box_leaves_the_companion_in_place(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    by_id_directory = by_id_directory_with(tmp_path)
    watch = BoxWatch(by_id_directory, None, companion.socket_path)
    watch.look_once()
    silent_device = BoxOnAPty(lambda request_line: None)
    try:
        by_id_directory_with(tmp_path, silent_device.port_path)
        watch.look_once()
        assert "hello" in silent_device.heard
        assert watch.snapshot()["box"]["board"] == "usb-camera"
        assert watch.fire_test_shot()["outputs"] == {"usb": "ok"}
    finally:
        silent_device.close()


def test_a_box_search_holding_the_serial_line_never_holds_up_the_cameras_shot(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    # Saying hello to a port that is not a box takes a few seconds under the box's lock (0.2.1
    # greeted it only now and then for that reason). Since 0.4.0 the camera has a lock of its
    # own, and a shot with no box found never takes the box's.
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path)
    watch.look_once()
    with watch.line_lock:
        assert watch.fire_test_shot()["outputs"] == {"usb": "ok"}


def test_no_socket_file_is_no_box_and_nothing_is_tried(tmp_path: Path) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, str(tmp_path / "absent.sock"))
    watch.look_once()
    assert watch.snapshot()["box"] == {"state": "no-box"}


def test_a_socket_file_left_by_a_stopped_companion_is_reported(tmp_path: Path) -> None:
    stale_path = "/tmp/li-stale-test.sock"
    Path(stale_path).unlink(missing_ok=True)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(stale_path)
    listener.close()
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", None, stale_path)
        watch.look_once()
        assert watch.snapshot()["box"]["state"] == "could-not-open"
    finally:
        Path(stale_path).unlink(missing_ok=True)


def test_the_companion_is_dropped_once_its_socket_goes_away(tmp_path: Path) -> None:
    pretend_companion = CompanionOnASocket()
    watch = BoxWatch(tmp_path / "no-by-id-here", None, pretend_companion.socket_path)
    watch.look_once()
    assert watch.snapshot()["box"]["state"] == "found"
    pretend_companion.close()
    watch.look_once()
    assert watch.snapshot()["box"]["state"] == "no-box"
    assert watch.snapshot()["usb_camera"] is None
    assert watch.companion_line is None
