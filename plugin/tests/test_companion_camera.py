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
from layer_intervalometer.companion_camera import CameraOnUsb, camera_in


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
    assert snapshot["usb_camera"]["camera"] == {"present": True, "model": "Canon EOS 1000D"}
    assert snapshot["box"]["camera"] == {"present": True, "model": "Canon EOS 1000D"}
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
