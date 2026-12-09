# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shot record in a file, so the page still has it after a restart (milestone 4).

Written whole after every change to the record, read back once at start. The file holds the
prints as `/status` reports them, oldest first, under `prints`. Read leniently: a print that does
not have the shape of one is dropped, and the rest are kept.

A print that was still being followed when the service stopped can never see its own end any
more: the next run starts a record of its own if the print is still going. So on the way back in
it is marked `service-restarted` rather than left "still being followed" for good.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from layer_intervalometer.json_file import read_json_object, write_json_object
from layer_intervalometer.shot_record import ASKED, SENT, PrintShots, ShotRecord

SERVICE_RESTARTED = "service-restarted"


def print_from_saved(saved: object) -> PrintShots | None:
    """One saved print, or None when it is not the shape of one."""
    if not isinstance(saved, dict):
        return None
    try:
        return PrintShots(
            filename=str(saved["filename"]),
            started_at=float(saved["started_at"]),
            ended=str(saved.get("ended") or SERVICE_RESTARTED),
            asked=int(saved.get("asked", 0)),
            confirmed=int(saved.get("confirmed", 0)),
            missed={str(reason): int(count) for reason, count in saved.get("missed", {}).items()},
            pictures_off=int(saved.get("pictures_off", 0)),
            last_shot=saved.get("last_shot") if isinstance(saved.get("last_shot"), dict) else None,
            by_output=saved_tallies(saved.get("by_output", {})),
            partly_missed={
                str(pair): int(count) for pair, count in saved.get("partly_missed", {}).items()
            },
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def saved_tallies(saved: dict[str, Any]) -> dict[str, dict[str, int]]:
    """The per-output counts (0.4.0); a record from before them has none."""
    return {
        str(output): {ASKED: int(tally[ASKED]), SENT: int(tally[SENT])}
        for output, tally in saved.items()
    }


def prints_from_saved(saved: dict[str, Any]) -> list[PrintShots]:
    listed = saved.get("prints")
    if not isinstance(listed, list):
        return []
    restored = [print_from_saved(entry) for entry in listed]
    return [followed for followed in restored if followed is not None]


def record_from_file(record_file: Path) -> tuple[ShotRecord, str | None]:
    """The record the file held, or an empty one and why it could not be read."""
    reading = read_json_object(record_file)
    if reading.content is None:
        return ShotRecord(), reading.problem
    return ShotRecord(restored=prints_from_saved(reading.content)), None


def write_record(record_file: Path, record: ShotRecord) -> str | None:
    """Write the record, oldest print first. None when written, otherwise why not."""
    oldest_first = [followed.as_report() for followed in record.prints]
    return write_json_object(record_file, {"prints": oldest_first})
