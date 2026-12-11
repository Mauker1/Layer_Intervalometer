# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The faults the box got past since it started, as the page shows them: asking `faults` now and
then, `fault-trace` when the count goes up, and keeping each in the history (since 0.0.27).

A box on firmware 0.4.1 or later answers or waits out every fault instead of stopping. Box
firmware 0.6.1 counts them and keeps the last one, and answers `faults` with one line
(DESIGN.md section 5): `faults count=<n>`, then, when there was one, `name=<exception name>`
(absent for a fault with no exception), `at=<ms after the box started>` and, as the rest of the
line, `where=<place>`, which has spaces in it. `fault-trace` answers the last one's traceback,
`trace count=<n> <traceback on one line>`. Together they take the place of reading `faults.txt`
off the box with mpremote (his calls, 2026-11-30 and 2026-12-05).

The box's count and last fault are lost when it is unplugged; the history the service writes
(`fault_history.py`) is the record that stays, and the service's log has each one too. A box on
an older firmware answers `unknown`, and nothing is shown or kept.

Since 0.6.0 the USB camera companion answers both too (companion 0.4.0), with the faults it got
past, and `box_watch.py` keeps a second watch for it, writing to the same history; its `at` is in
milliseconds since the companion started. An older companion answers `unknown`.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from dataclasses import dataclass
from typing import Any

from layer_intervalometer.box_question import ask_box
from layer_intervalometer.descriptor_line import DescriptorLine
from layer_intervalometer.fault_history import FaultHistory, SeenFault

FAULTS_REQUEST = "faults"
TRACE_REQUEST = "fault-trace"
COUNT_FIELD = "faults count="
TRACE_COUNT_FIELD = "trace count="
PLACE_FIELD = " where="
NAME_FIELD = "name="
AT_FIELD = "at="
# How the box writes a traceback on one line: a backslash and an `n` for a line ending, and a
# backslash doubled (`line_protocol.one_line_text` on the box).
ESCAPED = {"n": "\n", "\\": "\\"}
ESCAPE_PATTERN = re.compile(r"\\(.)", re.DOTALL)

FAULTS_REPLY_TIMEOUT_S = 2.0
# Faults are rare and change nothing on the page in a hurry: a look every half minute.
FAULTS_INTERVAL_S = 30.0

_log = logging.getLogger("bespok3d.layer_intervalometer")


@dataclass(frozen=True)
class BoxFaults:
    count: int
    name: str | None = None
    at_ms: int | None = None
    place: str | None = None

    def as_report(self) -> dict[str, Any]:
        return {"count": self.count, "name": self.name, "at_ms": self.at_ms, "place": self.place}


def whole_number(word: str) -> int | None:
    return int(word) if word.isdigit() else None


def named_fields(words: list[str]) -> dict[str, str] | None:
    """`name=` and `at=` words as a lookup, or None when any word is something else."""
    fields: dict[str, str] = {}
    for word in words:
        key, separator, value = word.partition("=")
        if not separator or f"{key}=" not in (NAME_FIELD, AT_FIELD):
            return None
        fields[key] = value
    return fields


def faults_in(answer_line: str) -> BoxFaults | None:
    """The faults a `faults` answer tells, or None when the line is not one."""
    head, separator, place = answer_line.strip().partition(PLACE_FIELD)
    if not head.startswith(COUNT_FIELD):
        return None
    words = head[len(COUNT_FIELD) :].split()
    count = whole_number(words[0]) if words else None
    fields = named_fields(words[1:])
    if count is None or fields is None:
        return None
    at_word = fields.get("at")
    at_ms = None if at_word is None else whole_number(at_word)
    return BoxFaults(count, fields.get("name"), at_ms, place if separator else None)


def unescaped(one_line: str) -> str:
    """The traceback as the box wrote it, from its one-line form. Any other escape stays."""
    return ESCAPE_PATTERN.sub(
        lambda escape: ESCAPED.get(escape.group(1), escape.group(0)), one_line
    )


def trace_in(answer_line: str) -> tuple[int, str | None] | None:
    """The count and traceback a `fault-trace` answer tells, or None when the line is not one."""
    line = answer_line.rstrip("\r\n")
    if not line.startswith(TRACE_COUNT_FIELD):
        return None
    count_word, _, trace = line[len(TRACE_COUNT_FIELD) :].partition(" ")
    count = whole_number(count_word)
    if count is None:
        return None
    return count, unescaped(trace) if trace else None


def ask_faults(line: DescriptorLine) -> BoxFaults | None:
    return ask_box(line, FAULTS_REQUEST, faults_in, FAULTS_REPLY_TIMEOUT_S)


def ask_trace(line: DescriptorLine, count: int) -> str | None:
    """The last fault's traceback, if the box still has the fault of that count as its last."""
    answer = ask_box(line, TRACE_REQUEST, trace_in, FAULTS_REPLY_TIMEOUT_S)
    if answer is None or answer[0] != count:
        return None
    return answer[1]


def seen_fault(faults: BoxFaults, box: dict[str, Any], trace: str | None) -> SeenFault:
    return SeenFault(
        seen_at=time.time(),
        board=box.get("board"),
        firmware=box.get("firmware"),
        count=faults.count,
        name=faults.name,
        at_ms=faults.at_ms,
        place=faults.place,
        trace=trace,
    )


class FaultsWatch:
    """The found box's faults as last asked. The box watch calls it with the port's lock held."""

    def __init__(self, history: FaultHistory) -> None:
        self.history = history
        self.lock = threading.Lock()
        self.faults: BoxFaults | None = None
        self.last_look = 0.0

    def report(self) -> dict[str, Any] | None:
        with self.lock:
            return None if self.faults is None else self.faults.as_report()

    def look_if_due(self, line: DescriptorLine, box: dict[str, Any]) -> None:
        if time.monotonic() - self.last_look < FAULTS_INTERVAL_S:
            return
        self.look_now(line, box)

    def look_now(self, line: DescriptorLine, box: dict[str, Any]) -> None:
        self.last_look = time.monotonic()
        faults = ask_faults(line)
        if self.has_risen(faults):
            assert faults is not None  # has_risen is False for None
            self.keep_in_history(line, box, faults)
        with self.lock:
            self.faults = faults

    def has_risen(self, faults: BoxFaults | None) -> bool:
        """A count above the last one seen from this box, or any fault on a box just found."""
        with self.lock:
            before = 0 if self.faults is None else self.faults.count
        return faults is not None and faults.count > before

    def keep_in_history(self, line: DescriptorLine, box: dict[str, Any], faults: BoxFaults) -> None:
        trace = ask_trace(line, faults.count)
        self.history.keep(seen_fault(faults, box, trace))
        _log.info(
            "%s got past %d faults since it started; the last: %s; traceback: %s",
            box.get("board") or "the box",
            faults.count,
            faults.as_report(),
            trace,
        )

    def clear(self) -> None:
        with self.lock:
            self.faults = None
        self.last_look = 0.0
