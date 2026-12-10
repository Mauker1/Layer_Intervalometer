# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The latest picture from a camera on USB, read for the page (since 0.5.0)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from companion_on_a_socket import CompanionOnASocket, answer_as_the_companion
from layer_intervalometer import box_finder, box_protocol
from layer_intervalometer.box_watch import BoxWatch
from layer_intervalometer.latest_picture import (
    PICTURE_DIRECTORY,
    latest_pictures,
    picture_bytes,
    picture_in,
)

THUMBNAIL_KEPT = {"shot": 4, "file": "/DCIM/DSC_0004.JPG", "at": 1_796_400_000.0}


@pytest.fixture(autouse=True)
def quick_greetings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        box_finder,
        "greet",
        lambda line: box_protocol.greet(line, reply_timeout_s=0.3, attempts=2, settle_s=0.0),
    )


@pytest.fixture
def kept(tmp_path: Path) -> Path:
    directory = tmp_path / "pictures"
    directory.mkdir()
    (directory / "thumbnail.jpg").write_bytes(b"\xff\xd8small")
    about = {"thumbnail": THUMBNAIL_KEPT, "picture": {"shot": 3, "file": "x", "at": 1.0}}
    (directory / "latest.json").write_text(json.dumps(about), encoding="utf-8")
    return directory


def answer_with_pictures(request_line: str) -> str:
    if request_line == "picture":
        return "picture saved"
    return answer_as_the_companion(request_line)


@pytest.fixture
def companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket(answer_with_pictures)
    yield pretend_companion
    pretend_companion.close()


@pytest.fixture
def older_companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket()
    yield pretend_companion
    pretend_companion.close()


def test_the_folder_is_the_one_the_companion_writes() -> None:
    assert PICTURE_DIRECTORY == "/tmp/layer-intervalometer-usb-pictures"


def test_only_a_picture_whose_file_is_there_is_reported(kept: Path) -> None:
    assert latest_pictures(kept) == {"thumbnail": THUMBNAIL_KEPT}


def test_no_folder_is_no_picture(tmp_path: Path) -> None:
    assert latest_pictures(tmp_path / "none") == {}


def test_only_the_two_pictures_are_ever_read(kept: Path) -> None:
    assert picture_bytes(kept, "thumbnail") == b"\xff\xd8small"
    assert picture_bytes(kept, "picture") is None
    assert picture_bytes(kept, "latest") is None
    assert picture_bytes(kept, "../thumbnail") is None


def test_a_picture_answer_is_its_result_word() -> None:
    assert picture_in("picture saved") == "saved"
    assert picture_in("picture raw-only") == "raw-only"
    assert picture_in("fired 1 usb=ok") is None
    assert picture_in("picture") is None


def test_the_companion_is_asked_for_the_whole_picture(
    tmp_path: Path, companion: CompanionOnASocket, kept: Path
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, companion.socket_path)
    watch.look_once()
    assert watch.fetch_picture() == {"outcome": "saved"}
    assert "picture" in companion.heard


def test_an_older_companion_cannot_send_a_picture(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, older_companion.socket_path)
    watch.look_once()
    assert watch.fetch_picture() == {"outcome": "not-supported"}


def test_with_no_companion_no_picture_is_asked_for(tmp_path: Path) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, str(tmp_path / "no.sock"))
    watch.look_once()
    assert watch.fetch_picture() == {"outcome": "no-box"}
