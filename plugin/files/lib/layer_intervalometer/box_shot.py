# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Asking a found box to fire once, and reading what it answers (DESIGN.md section 5).

The printer sends `fire <number>`, and since 0.0.20 to a box on firmware 0.5.0 or later
`fire <number> <outputs>`, the outputs chosen in the order to fire them (`output_choice.py`). The
box fires them, or every output it has when none are named, and answers
`fired <number> <output>=<ok or reason> ...`. The number comes back so that a late answer to an
older shot is never taken for this one: a `fired` line carrying another number is skipped.

What one shot comes to:

- `fired`: the box answered for this shot. Each output says `ok` or a one-word reason. For
  Bluetooth `ok` means the phone was sent the key, never that its camera took the picture.
- `no-answer`: nothing answered for this shot in time. The caller drops the box, so the next
  shot starts with `hello` again.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from layer_intervalometer.descriptor_line import DescriptorLine
from layer_intervalometer.socket_line import SocketLine

FIRE_REQUEST = "fire"
FIRED_ANSWER = "fired"
OUTPUT_SEPARATOR = ","

# `fired` and the shot's number come first; each output follows as `<output>=<ok or reason>`.
LEADING_WORDS = 2

SHOT_FIRED = "fired"
SHOT_NOT_ANSWERED = "no-answer"

# The longest shot a box answers after: on box 0.6.0 the cable (0.35 s), the servo (1.1 s) and the
# four infrared codes with their pauses (about 0.8 s), some 2.3 s; 2.0 s was set for the S3's
# 60 ms key press and would let such a box go (0.0.26). A box that does not answer is let go later.
FIRE_REPLY_TIMEOUT_S = 5.0
# The USB camera companion answers once its camera has confirmed the shot. Through CHDK that is
# once the picture is saved, 4.5 to 6 s on a tester's ELPH 170 IS (2026-12-09), and the companion
# waits up to 8 s (usb 0.2.1); this leaves it the margin (0.3.4). The shot waits on the thread
# that follows the print, but such a camera can take no other picture meanwhile, and a macro that
# arms itself keeps parking (`parked_shots.py`).
COMPANION_FIRE_REPLY_TIMEOUT_S = 9.0


@dataclass(frozen=True)
class ShotResult:
    """What one `fire` came to, per output when the box answered."""

    outcome: str
    shot_number: int
    output_results: dict[str, str] = field(default_factory=dict)
    unexpected_lines: tuple[str, ...] = field(default_factory=tuple)


def output_results_in(answer_line: str, shot_number: int) -> dict[str, str] | None:
    """The per-output results of a `fired` line for this shot, or None for any other line."""
    words = answer_line.split()
    if words[:LEADING_WORDS] != [FIRED_ANSWER, str(shot_number)]:
        return None
    pairs = [word.partition("=") for word in words[LEADING_WORDS:]]
    if any(not separator for _, separator, _ in pairs):
        return None
    return {output: result for output, _, result in pairs}


def is_a_late_answer(answer_line: str, shot_number: int) -> bool:
    """A `fired` line for an older shot: skipped, not counted as unexpected."""
    words = answer_line.split()
    return words[:1] == [FIRED_ANSWER] and words[1:LEADING_WORDS] not in ([], [str(shot_number)])


def fire_line(shot_number: int, chosen: list[str] | None) -> str:
    """`fire <number>`, with the chosen outputs after it when there is a choice to send."""
    if chosen is None:
        return f"{FIRE_REQUEST} {shot_number}"
    return f"{FIRE_REQUEST} {shot_number} {OUTPUT_SEPARATOR.join(chosen)}"


def reply_timeout_for(line: DescriptorLine) -> float:
    """How long to wait for the answer: longer for the USB camera companion than for a box."""
    if isinstance(line, SocketLine):
        return COMPANION_FIRE_REPLY_TIMEOUT_S
    return FIRE_REPLY_TIMEOUT_S


def fire(
    line: DescriptorLine,
    shot_number: int,
    chosen: list[str] | None = None,
    reply_timeout_s: float | None = None,
) -> ShotResult:
    """Ask the box to fire once, and wait a bounded time for its answer to this shot.

    Never raises for a port that fails: a port that will not take the line or closes under it is
    a shot nobody answered, with the error as the detail.
    """
    timeout_s = reply_timeout_for(line) if reply_timeout_s is None else reply_timeout_s
    try:
        return exchange(line, fire_line(shot_number, chosen), shot_number, timeout_s)
    except OSError as line_error:
        return ShotResult(SHOT_NOT_ANSWERED, shot_number, unexpected_lines=(str(line_error),))


def exchange(
    line: DescriptorLine, request_line: str, shot_number: int, reply_timeout_s: float
) -> ShotResult:
    line.discard_input()
    line.write_line(request_line)
    deadline = time.monotonic() + reply_timeout_s
    unexpected: list[str] = []
    while (remaining_s := deadline - time.monotonic()) > 0:
        answer_line = line.read_line(remaining_s)
        if answer_line is None:
            break
        output_results = output_results_in(answer_line, shot_number)
        if output_results is not None:
            return ShotResult(SHOT_FIRED, shot_number, output_results)
        if answer_line.strip() and not is_a_late_answer(answer_line, shot_number):
            unexpected.append(answer_line)
    return ShotResult(SHOT_NOT_ANSWERED, shot_number, unexpected_lines=tuple(unexpected))
