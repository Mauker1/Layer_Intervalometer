# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The faults the companion got past since it started, for Layer Intervalometer to ask about.

Since 0.4.0 the companion answers `faults` and `fault-trace` as box firmware 0.6.1 does
(DESIGN.md section 5), so the plugin keeps them in the same history and shows them on the same
card as the box's (his calls, 2026-12-11). A fault here is one of two things, and nothing else:

- the camera process ended without being asked to, which is how a crash inside libgphoto2 shows
  (`camera_process.py`): its exit code, and the signal that ended it, with no traceback, since
  native code leaves none;
- an error the companion caught and kept going after: answering a line, firing a shot, keeping a
  picture, or looking after the camera between shots (`camera_worker.py`), with its traceback.

A shot the camera refused (`error-gphoto2-7`) is not a fault: it is that shot's miss, counted on
the print card already. The count and the last fault are kept in memory, and lost when the
companion stops, as the box's are when it is unplugged; the plugin's history is the record.

The camera process sends its faults to the companion over its pipe as `Fault` records
(`camera_process.py`), so the companion answers for both processes.
"""

from __future__ import annotations

import logging
import threading
import time
import traceback
from typing import NamedTuple

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

# The end of a traceback is kept: it ends with the frame that raised and the error.
TRACE_MAX_CHARACTERS = 4000


class Fault(NamedTuple):
    """One fault: where it happened, the exception's name, and its traceback, when there is one."""

    place: str
    name: str | None = None
    trace: str | None = None


def fault_of(place: str, error: BaseException) -> Fault:
    trace = "".join(traceback.format_exception(error))[-TRACE_MAX_CHARACTERS:]
    return Fault(place, type(error).__name__, trace)


def one_line_text(text: str) -> str:
    """Text that fits on one line and reads back exactly, as the box writes it: each backslash
    doubled, each line ending as a backslash and an `n`, each carriage return dropped."""
    return text.replace("\\", "\\\\").replace("\r", "").replace("\n", "\\n")


class FaultLog:
    """The count since the companion started, and the last fault. Noted from several threads."""

    def __init__(self) -> None:
        self.started = time.monotonic()
        self.lock = threading.Lock()
        self.count = 0
        self.last: Fault | None = None
        self.last_at_ms: int | None = None

    def note(self, fault: Fault) -> None:
        with self.lock:
            self.count += 1
            self.last = fault
            self.last_at_ms = round((time.monotonic() - self.started) * 1000)
            count = self.count
        _log.info("fault %d since the companion started: %s (%s)", count, fault.place, fault.name)

    def faults_answer(self) -> str:
        """`faults count=<n>`, then the last one's name, when, and where, the place last."""
        with self.lock:
            count, last, at_ms = self.count, self.last, self.last_at_ms
        words = [f"faults count={count}"]
        if last is None:
            return words[0]
        if last.name is not None:
            words.append(f"name={last.name}")
        words.append(f"at={at_ms}")
        words.append(f"where={last.place}")
        return " ".join(words)

    def trace_answer(self) -> str:
        """`trace count=<n>`, then the last fault's traceback on one line, when it has one."""
        with self.lock:
            count, last = self.count, self.last
        head = f"trace count={count}"
        if last is None or last.trace is None:
            return head
        return f"{head} {one_line_text(last.trace)}"
