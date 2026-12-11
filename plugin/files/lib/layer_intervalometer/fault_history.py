# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The faults the boxes got past, as the service saw them, kept in a file (since 0.0.27).

A box on firmware 0.6.1 or later keeps only its count and its last fault, and loses both when it
is unplugged (`box_faults.py`). Each time the count goes up the service writes the last fault
here: when it saw it, which box (board and firmware), the count, the fault's name, where and when
on the box it happened, and its traceback. The page's "Box faults" card reads it. It takes the
place of `faults.txt` on the box's flash (his calls, 2026-11-30 and 2026-12-05: keep the traces).

The newest HISTORY_LENGTH are kept, oldest first in the file. A fault already kept is not kept
twice: the service restarting asks the same box again and is told the same last fault. Read
leniently, as the shot record is (`json_file.py`): an entry that is not the shape of one is
dropped, and a file that cannot be read or written is said on the page, never raised.
"""

from __future__ import annotations

import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from layer_intervalometer.json_file import read_json_object, write_json_object

HISTORY_LENGTH = 20


@dataclass(frozen=True)
class SeenFault:
    """One fault as the service saw it. `at_ms` is on the box's clock, from its start."""

    seen_at: float
    board: str | None
    firmware: str | None
    count: int
    name: str | None
    at_ms: int | None
    place: str | None
    trace: str | None

    def is_the_same_as(self, other: SeenFault) -> bool:
        """The same fault seen again: the same box's same count, place and time on its clock."""
        return (self.board, self.firmware, self.count, self.at_ms, self.place) == (
            other.board,
            other.firmware,
            other.count,
            other.at_ms,
            other.place,
        )


def text_or_none(saved: dict[str, Any], key: str) -> str | None:
    value = saved.get(key)
    return None if value is None else str(value)


def number_or_none(saved: dict[str, Any], key: str) -> int | None:
    value = saved.get(key)
    return None if value is None else int(value)


def fault_from_saved(saved: object) -> SeenFault | None:
    """One saved fault, or None when it is not the shape of one."""
    if not isinstance(saved, dict):
        return None
    try:
        return SeenFault(
            seen_at=float(saved["seen_at"]),
            board=text_or_none(saved, "board"),
            firmware=text_or_none(saved, "firmware"),
            count=int(saved["count"]),
            name=text_or_none(saved, "name"),
            at_ms=number_or_none(saved, "at_ms"),
            place=text_or_none(saved, "place"),
            trace=text_or_none(saved, "trace"),
        )
    except (KeyError, TypeError, ValueError):
        return None


class FaultHistory:
    """The faults seen, newest last, and where they are kept. Safe to use from any thread."""

    def __init__(self, history_file: Path | None) -> None:
        self.history_file = history_file
        self.lock = threading.Lock()
        self.faults: list[SeenFault] = []
        self.problem: str | None = None
        if history_file is not None:
            self.read_from(history_file)

    def read_from(self, history_file: Path) -> None:
        reading = read_json_object(history_file)
        self.problem = reading.problem
        listed = (reading.content or {}).get("faults")
        restored = [fault_from_saved(saved) for saved in listed or []]
        self.faults = [fault for fault in restored if fault is not None][-HISTORY_LENGTH:]

    def keep(self, fault: SeenFault) -> None:
        """Add a fault unless it is kept already, and write the file. Since 0.6.0 every kept fault
        is compared, not the newest alone: the box and the companion add to the same list, so the
        same fault told again after a restart may no longer be the newest."""
        with self.lock:
            if any(kept.is_the_same_as(fault) for kept in self.faults):
                return
            self.faults = [*self.faults, fault][-HISTORY_LENGTH:]
            self.write()

    def write(self) -> None:
        if self.history_file is None:
            return
        content = {"faults": [asdict(fault) for fault in self.faults]}
        self.problem = write_json_object(self.history_file, content)

    def report(self) -> dict[str, Any]:
        """What the page shows: newest first, and whether they are kept in a file."""
        with self.lock:
            return {
                "faults": [asdict(fault) for fault in reversed(self.faults)],
                "kept_in_file": self.history_file is not None,
                "problem": self.problem,
            }
