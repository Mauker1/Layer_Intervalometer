# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the USB camera companion has a camera open, as the page is told (since 0.5.0)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from companion_on_a_socket import CompanionOnASocket, answer_as_the_companion
from layer_intervalometer import box_finder, box_protocol
from layer_intervalometer.box_watch import BoxWatch
from layer_intervalometer.companion_camera import CameraOnUsb, camera_in, card_in, pictures_in


@pytest.fixture(autouse=True)
def quick_greetings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        box_finder,
        "greet",
        lambda line: box_protocol.greet(line, reply_timeout_s=0.3, attempts=2, settle_s=0.0),
    )


def answer_with_a_camera(request_line: str) -> str:
    if request_line == "camera":
        return "camera present=yes model=Canon EOS 1000D"
    return answer_as_the_companion(request_line)


@pytest.fixture
def companion_with_a_camera() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket(answer_with_a_camera)
    yield pretend_companion
    pretend_companion.close()


@pytest.fixture
def older_companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket()
    yield pretend_companion
    pretend_companion.close()


def test_a_camera_answer_names_the_camera() -> None:
    assert camera_in("camera present=yes model=Canon EOS 1000D") == CameraOnUsb(
        present=True, model="Canon EOS 1000D"
    )
    assert camera_in("camera present=no") == CameraOnUsb(present=False, model="")


@pytest.mark.parametrize(
    "line",
    [
        "camera",
        "camera present=yes",
        "camera present=yes model=",
        "camera present=maybe",
        "fired 1",
    ],
)
def test_anything_else_is_not_a_camera_answer(line: str) -> None:
    assert camera_in(line) is None


def test_the_companions_camera_is_reported_once_it_is_found(
    tmp_path: Path, companion_with_a_camera: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion_with_a_camera.socket_path)
    watch.look_once()
    snapshot = watch.snapshot()
    assert snapshot["usb_camera"]["camera"] == {
        "present": True,
        "model": "Canon EOS 1000D",
        "card": None,
        "pictures": None,
    }
    assert snapshot["box"]["camera"] == snapshot["usb_camera"]["camera"]
    assert "camera" in companion_with_a_camera.heard


def test_an_older_companion_says_nothing_of_its_camera(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, older_companion.socket_path)
    watch.look_once()
    assert "camera" not in watch.snapshot()["usb_camera"]


def test_the_camera_is_forgotten_with_the_companion(
    tmp_path: Path, companion_with_a_camera: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion_with_a_camera.socket_path)
    watch.look_once()
    watch.drop_companion(None)
    assert watch.snapshot()["usb_camera"] is None
    assert watch.camera_on_usb.report() is None


def answer_with_a_camera_and_no_card(request_line: str) -> str:
    if request_line == "card":
        return "card no"
    return answer_with_a_camera(request_line)


def test_a_camera_with_no_card_is_reported_as_such(tmp_path: Path) -> None:
    # A 1000D with its card left in a computer, on a U1, 2026-12-11 (companion 0.4.1 and later).
    pretend_companion = CompanionOnASocket(answer_with_a_camera_and_no_card)
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", None, pretend_companion.socket_path)
        watch.look_once()
        assert watch.snapshot()["usb_camera"]["camera"]["card"] is False
        assert "card" in pretend_companion.heard
    finally:
        pretend_companion.close()


@pytest.mark.parametrize(
    ("line", "has_card"),
    [("card yes", True), ("card no", False), ("card unknown", None), ("unknown", None)],
)
def test_a_card_answer_says_yes_no_or_nothing(line: str, has_card: bool | None) -> None:
    assert card_in(line) is has_card


def test_a_card_is_not_asked_of_no_camera(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, older_companion.socket_path)
    watch.look_once()
    assert "card" not in older_companion.heard


def answer_with_a_camera_on_chdk(request_line: str) -> str:
    if request_line == "camera":
        return "camera present=yes model=Canon PowerShot ELPH 170 IS"
    if request_line == "sends-pictures":
        return "sends-pictures chdk-no-pictures"
    return answer_as_the_companion(request_line)


def test_a_camera_on_chdk_is_reported_as_sending_no_pictures(tmp_path: Path) -> None:
    # Cameron's ELPH 170 IS on CHDK, 2026-12-13: reads after the first fail (companion 0.4.2).
    pretend_companion = CompanionOnASocket(answer_with_a_camera_on_chdk)
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", None, pretend_companion.socket_path)
        watch.look_once()
        assert watch.snapshot()["usb_camera"]["camera"]["pictures"] == "chdk-no-pictures"
        assert "sends-pictures" in pretend_companion.heard
    finally:
        pretend_companion.close()


@pytest.mark.parametrize(
    ("line", "pictures"),
    [
        ("sends-pictures yes", "yes"),
        ("sends-pictures chdk-no-pictures", "chdk-no-pictures"),
        ("sends-pictures unknown", None),
        ("sends-pictures something-new", None),
        ("unknown", None),
    ],
)
def test_a_sends_pictures_answer_says_yes_why_not_or_nothing(
    line: str, pictures: str | None
) -> None:
    assert pictures_in(line) == pictures


def test_sends_pictures_is_not_asked_of_no_camera(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, older_companion.socket_path)
    watch.look_once()
    assert "sends-pictures" not in older_companion.heard
