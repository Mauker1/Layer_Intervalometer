# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The USB camera companion's faults, kept beside the box's (plugin 0.6.0, companion 0.4.0)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from box_on_a_pty import BoxOnAPty
from companion_on_a_socket import CompanionOnASocket, answer_as_the_companion
from layer_intervalometer import box_faults, box_finder, box_protocol, box_watch
from layer_intervalometer.box_faults import BoxFaults, faults_in
from layer_intervalometer.box_watch import BoxWatch
from layer_intervalometer.fault_history import FaultHistory
from test_box_faults import MICROPYTHON_BOARD, answer_as_a_0_6_1_box

# As companion 0.4.0 answers after a crash of its camera process: no name, no traceback.
CRASH_LINE = "faults count=2 at=5120 where=the camera process ended, exit code -11, SIGSEGV"


def answer_with_faults(request_line: str) -> str:
    if request_line == "faults":
        return CRASH_LINE
    if request_line == "fault-trace":
        return "trace count=2"
    return answer_as_the_companion(request_line)


@pytest.fixture(autouse=True)
def quick_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        box_finder,
        "greet",
        lambda line: box_protocol.greet(line, reply_timeout_s=0.3, attempts=2, settle_s=0.0),
    )
    monkeypatch.setattr(box_faults, "FAULTS_INTERVAL_S", 0.0)
    monkeypatch.setattr(box_faults, "FAULTS_REPLY_TIMEOUT_S", 0.3)
    monkeypatch.setattr(box_watch, "RECHECK_INTERVAL_S", 3600.0)


@pytest.fixture
def companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket(answer_with_faults)
    yield pretend_companion
    pretend_companion.close()


@pytest.fixture
def older_companion() -> Iterator[CompanionOnASocket]:
    pretend_companion = CompanionOnASocket()
    yield pretend_companion
    pretend_companion.close()


def test_the_companions_crash_line_reads_as_a_fault_with_no_name() -> None:
    assert faults_in(CRASH_LINE) == BoxFaults(
        2, None, 5120, "the camera process ended, exit code -11, SIGSEGV"
    )


def test_a_found_companion_is_asked_its_faults_and_they_go_into_the_history(
    tmp_path: Path, companion: CompanionOnASocket
) -> None:
    history = FaultHistory(tmp_path / "box-faults.json")
    watch = BoxWatch(tmp_path / "no-by-id", None, companion.socket_path, fault_history=history)
    watch.look_once()
    assert "faults" in companion.heard
    assert watch.snapshot()["usb_camera"]["faults"]["count"] == 2
    kept = history.report()["faults"]
    assert [(fault["board"], fault["count"], fault["trace"]) for fault in kept] == [
        ("usb-camera", 2, None)
    ]


def test_an_older_companion_has_no_faults_in_its_report(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id", None, older_companion.socket_path)
    watch.look_once()
    assert "faults" in older_companion.heard
    assert "faults" not in watch.snapshot()["usb_camera"]
    assert watch.fault_history()["faults"] == []


def test_asking_now_asks_the_box_and_the_companion_into_one_history(
    tmp_path: Path, companion: CompanionOnASocket, monkeypatch: pytest.MonkeyPatch
) -> None:
    by_id_directory = tmp_path / "by-id"
    by_id_directory.mkdir()
    box = BoxOnAPty(answer_as_a_0_6_1_box)
    try:
        (by_id_directory / MICROPYTHON_BOARD).symlink_to(box.port_path)
        monkeypatch.setattr(box_faults, "FAULTS_INTERVAL_S", 3600.0)
        watch = BoxWatch(by_id_directory, None, companion.socket_path)
        watch.look_once()
        answer = watch.ask_faults_now()
    finally:
        box.close()
    assert answer["outcome"] == "asked"
    assert answer["box_faults"]["count"] == 3
    assert answer["usb_camera_faults"]["count"] == 2
    assert {fault["board"] for fault in answer["faults"]} == {"esp32-s3", "usb-camera"}


def test_asking_now_with_the_companion_alone_leaves_the_box_out_of_the_answer(
    tmp_path: Path, older_companion: CompanionOnASocket
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id", None, older_companion.socket_path)
    watch.look_once()
    answer = watch.ask_faults_now()
    assert answer["outcome"] == "asked"
    assert "box_faults" not in answer
    assert answer["usb_camera_faults"] is None


def test_the_same_fault_is_kept_once_even_when_another_came_in_between(tmp_path: Path) -> None:
    history = FaultHistory(tmp_path / "box-faults.json")
    companion_fault = box_faults.seen_fault(
        BoxFaults(2, None, 5120, "crash"), {"board": "usb-camera", "firmware": "0.4.0"}, None
    )
    box_fault = box_faults.seen_fault(
        BoxFaults(3, "UnicodeError", 35120, "x"), {"board": "esp32-s3", "firmware": "0.6.1"}, "t"
    )
    history.keep(companion_fault)
    history.keep(box_fault)
    history.keep(companion_fault)  # the plugin restarted and asked the companion again
    assert len(history.report()["faults"]) == 2
