# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The companion's faults, answered as box firmware 0.6.1 answers `faults` and `fault-trace`."""

from __future__ import annotations

import re

from layer_intervalometer_usb.answers import CompanionCamera, answer_to
from layer_intervalometer_usb.fault_log import Fault, FaultLog, fault_of


def never_fired(shot_number: int) -> str:
    raise AssertionError(f"fired shot {shot_number} for a request that was not a fire")


def no_camera() -> str | None:
    return None


def raised(error: Exception) -> Exception:
    try:
        raise error
    except Exception as caught:  # the traceback is filled in only once it is raised
        return caught


def test_no_fault_yet_is_a_count_of_nothing() -> None:
    faults = FaultLog()
    assert faults.faults_answer() == "faults count=0"
    assert faults.trace_answer() == "trace count=0"


def test_the_last_fault_is_told_with_its_name_its_time_and_its_place_last() -> None:
    faults = FaultLog()
    faults.note(fault_of("firing shot 3", raised(ValueError("no"))))
    words = faults.faults_answer().split(" where=")
    assert words[1] == "firing shot 3"
    head = words[0].split()
    assert head[:2] == ["faults", "count=1"]
    assert head[2] == "name=ValueError"
    assert head[3].startswith("at=") and head[3][3:].isdigit()


def test_a_crash_has_its_place_alone_with_no_name_and_no_traceback() -> None:
    faults = FaultLog()
    faults.note(Fault("the camera process ended, exit code -11, SIGSEGV"))
    answer = faults.faults_answer()
    assert "name=" not in answer
    assert answer.endswith(" where=the camera process ended, exit code -11, SIGSEGV")
    assert faults.trace_answer() == "trace count=1"


def test_the_traceback_comes_on_one_line_and_reads_back_exactly() -> None:
    faults = FaultLog()
    fault = fault_of("keeping a thumbnail", raised(OSError("a\\b")))
    faults.note(fault)
    answer = faults.trace_answer()
    assert "\n" not in answer
    assert answer.startswith("trace count=1 ")
    one_line = answer[len("trace count=1 ") :]
    assert fault.trace is not None
    read_back = re.sub(r"\\(.)", lambda escape: {"n": "\n"}.get(escape[1], escape[1]), one_line)
    assert read_back == fault.trace.replace("\r", "")


def test_the_companion_answers_faults_and_fault_trace_on_its_socket() -> None:
    faults = FaultLog()
    faults.note(fault_of("firing shot 1", raised(KeyError("x"))))
    answer = answer_to("faults", CompanionCamera(never_fired, no_camera), faults=faults)
    assert answer.startswith("faults count=1 name=KeyError at=")
    no_camera_open = CompanionCamera(never_fired, no_camera)
    assert answer_to("fault-trace", no_camera_open, faults=faults).startswith(
        "trace count=1 Traceback"
    )


def test_with_no_fault_log_faults_is_unknown_as_before() -> None:
    assert answer_to("faults", CompanionCamera(never_fired, no_camera)) == "unknown"
