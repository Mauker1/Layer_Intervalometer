# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The USB camera companion, found and fired as one more box (DESIGN.md section 4.8)."""

from __future__ import annotations

import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
from box_on_a_pty import BoxOnAPty
from companion_on_a_socket import CompanionOnASocket
from layer_intervalometer import box_finder, box_protocol, box_shot, box_watch
from layer_intervalometer.box_watch import BoxWatch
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


def test_a_box_plugged_in_wins_over_the_companion(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    box = BoxOnAPty()
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path, companion.socket_path)
        watch.look_once()
        assert watch.snapshot()["box"]["board"] == "esp32-s3"
        assert companion.heard == []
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


def test_a_box_plugged_in_after_the_companion_takes_its_place(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    # Before 0.2.1 a found companion was kept, and a box plugged in later was never greeted.
    by_id_directory = by_id_directory_with(tmp_path)
    watch = BoxWatch(by_id_directory, None, companion.socket_path)
    watch.look_once()
    assert watch.snapshot()["box"]["board"] == "usb-camera"
    box = BoxOnAPty()
    try:
        by_id_directory_with(tmp_path, box.port_path)
        watch.look_once()
        assert watch.snapshot()["box"]["board"] == "esp32-s3"
        assert watch.fire_test_shot()["outputs"] == {"bluetooth": "ok"}
        assert box.heard[-1] == "fire 1"
        assert companion.heard == ["hello"]
    finally:
        box.close()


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


def test_beside_the_companion_a_port_is_greeted_again_only_at_a_recheck(
    tmp_path: Path, companion: CompanionOnASocket, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A port that is not a box costs a few seconds of hello under the line lock; it must not
    # cost them at every look, or a shot would wait behind it every five seconds.
    silent_device = BoxOnAPty(lambda request_line: None)
    try:
        by_id_directory = by_id_directory_with(tmp_path, silent_device.port_path)
        watch = BoxWatch(by_id_directory, None, companion.socket_path)
        watch.look_once()
        assert watch.snapshot()["box"]["board"] == "usb-camera"
        hellos_when_found = silent_device.heard.count("hello")
        watch.look_once()
        assert silent_device.heard.count("hello") == hellos_when_found
        monkeypatch.setattr(box_watch, "RECHECK_INTERVAL_S", 0.0)
        watch.look_once()
        assert silent_device.heard.count("hello") > hellos_when_found
        assert watch.snapshot()["box"]["board"] == "usb-camera"
    finally:
        silent_device.close()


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
    assert watch.line is None
