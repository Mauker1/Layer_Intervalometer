# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shot record written to a file and read back, and what a damaged file reads as."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from layer_intervalometer.print_tracker import PrintEnded, PrintStarted
from layer_intervalometer.shot_policy import LAYER_SHOT, DueShot
from layer_intervalometer.shot_record import ShotRecord
from layer_intervalometer.shot_record_file import (
    SERVICE_RESTARTED,
    record_from_file,
    write_record,
)

SENT: dict[str, Any] = {"outcome": "fired", "shot": 1, "outputs": {"bluetooth": "ok"}}


def finished_print(filename: str, started_at: float) -> ShotRecord:
    record = ShotRecord()
    record.event_seen(PrintStarted(filename), started_at)
    record.shot_taken(DueShot(LAYER_SHOT, layer=0), SENT)
    record.event_seen(PrintEnded("complete"), started_at + 60)
    return record


def test_a_record_reads_back_as_it_was_written(tmp_path: Path) -> None:
    record_file = tmp_path / "var" / "lib" / "layer-intervalometer" / "shots.json"
    record = finished_print("example-cube.gcode", 1000.0)
    record.event_seen(PrintStarted("example-second.gcode"), 2000.0)
    record.event_seen(PrintEnded("cancelled"), 2001.0)

    assert write_record(record_file, record) is None
    restored, problem = record_from_file(record_file)

    assert problem is None
    assert restored.as_report() == record.as_report()


def test_the_file_lists_the_oldest_print_first(tmp_path: Path) -> None:
    record_file = tmp_path / "shots.json"
    record = finished_print("example-first.gcode", 1.0)
    record.event_seen(PrintStarted("example-second.gcode"), 2.0)
    write_record(record_file, record)
    saved = json.loads(record_file.read_text(encoding="utf-8"))
    assert [entry["filename"] for entry in saved["prints"]] == [
        "example-first.gcode",
        "example-second.gcode",
    ]


def test_a_print_still_followed_when_the_service_stopped_reads_back_as_cut_off(
    tmp_path: Path,
) -> None:
    record_file = tmp_path / "shots.json"
    record = ShotRecord()
    record.event_seen(PrintStarted("example-cube.gcode"), 1.0)
    write_record(record_file, record)
    restored, _problem = record_from_file(record_file)
    assert restored.as_report()[0]["ended"] == SERVICE_RESTARTED


def test_no_file_is_an_empty_record_and_no_problem(tmp_path: Path) -> None:
    restored, problem = record_from_file(tmp_path / "never-written.json")
    assert restored.as_report() == []
    assert problem is None


def test_a_damaged_file_is_an_empty_record_and_says_why(tmp_path: Path) -> None:
    record_file = tmp_path / "shots.json"
    record_file.write_text("{ not json", encoding="utf-8")
    restored, problem = record_from_file(record_file)
    assert restored.as_report() == []
    assert problem is not None
    assert "could not be read" in problem


def test_an_entry_that_is_not_a_print_is_dropped_and_the_rest_kept(tmp_path: Path) -> None:
    record_file = tmp_path / "shots.json"
    good = finished_print("example-cube.gcode", 1.0).as_report()[0]
    record_file.write_text(
        json.dumps({"prints": [good, {"filename": "example-no-start.gcode"}, "not a print"]}),
        encoding="utf-8",
    )
    restored, _problem = record_from_file(record_file)
    assert [entry["filename"] for entry in restored.as_report()] == ["example-cube.gcode"]


def test_a_record_that_cannot_be_written_says_why(tmp_path: Path) -> None:
    in_the_way = tmp_path / "a-file-not-a-directory"
    in_the_way.write_text("", encoding="utf-8")
    problem = write_record(in_the_way / "shots.json", ShotRecord())
    assert problem is not None
    assert "could not be written" in problem


def test_the_per_output_counts_read_back_and_an_older_record_has_none(tmp_path: Path) -> None:
    record_file = tmp_path / "shots.json"
    record = ShotRecord()
    record.event_seen(PrintStarted("example-cube.gcode"), 1000.0)
    record.shot_taken(
        DueShot(LAYER_SHOT, layer=0),
        {"outcome": "fired", "shot": 1, "outputs": {"servo": "ok", "usb": "slow"}},
    )
    assert write_record(record_file, record) is None
    restored, _ = record_from_file(record_file)
    printed = restored.as_report()[0]
    assert printed["by_output"] == {
        "servo": {"asked": 1, "sent": 1},
        "usb": {"asked": 1, "sent": 0},
    }
    assert printed["partly_missed"] == {"usb=slow": 1}
    saved = json.loads(record_file.read_text(encoding="utf-8"))
    for entry in saved["prints"]:
        del entry["by_output"], entry["partly_missed"]
    record_file.write_text(json.dumps(saved), encoding="utf-8")
    older, _ = record_from_file(record_file)
    assert older.as_report()[0]["by_output"] == {}
