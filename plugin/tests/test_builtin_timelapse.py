# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the printer's own built-in timelapse records, read out of Moonraker's answer.

The shapes follow what his U1 answered on 2026-12-08 (`timelapse: {"is_active": true}` beside
`print_task_config`); any other printer leaves the object out (DESIGN.md 4.10).
"""

from __future__ import annotations

from layer_intervalometer.builtin_timelapse import (
    BUILTIN_TIMELAPSE_QUERY,
    builtin_timelapse_in,
)
from layer_intervalometer.moonraker import FOLLOW_QUERY, reading_of


def answer_with(status: dict[str, object]) -> dict[str, object]:
    return {"result": {"status": {"print_stats": {"state": "printing"}, **status}}}


def test_a_recording_timelapse_reads_true_and_a_stopped_one_false() -> None:
    assert builtin_timelapse_in(answer_with({"timelapse": {"is_active": True}})) is True
    assert builtin_timelapse_in(answer_with({"timelapse": {"is_active": False}})) is False


def test_a_printer_without_one_reads_none() -> None:
    assert builtin_timelapse_in(answer_with({})) is None
    assert builtin_timelapse_in("not an answer") is None
    assert builtin_timelapse_in({"result": None}) is None


def test_anything_but_true_is_not_recording() -> None:
    assert builtin_timelapse_in(answer_with({"timelapse": {"is_active": 1}})) is False
    assert builtin_timelapse_in(answer_with({"timelapse": {}})) is False


def test_the_poll_asks_for_it_and_the_reading_carries_it() -> None:
    assert FOLLOW_QUERY.endswith(f"&{BUILTIN_TIMELAPSE_QUERY}")
    recording = reading_of(answer_with({"timelapse": {"is_active": True}}))
    assert recording.builtin_timelapse is True
    assert reading_of(answer_with({})).builtin_timelapse is None
