# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Per print: the shots asked for, the ones the box confirmed, and the ones missed and why.

Plain logic, fed the tracker's events and each shot's report, so a whole print is a list of
values in a test. The last few prints are kept; since 0.0.7 they are also written to a file
after every change and read back at start (`shot_record_file.py`), so a restart no longer clears
them (your call on 2026-11-19: a file comes with the settings of milestone 4).

What the words mean, as the page shows them:

- **asked**: a shot was due and the box was asked to fire, or would have been had one been found.
- **confirmed**: the box answered for that shot with at least one output `ok`. Over Bluetooth
  that is "sent": the phone was sent the key. Whether the camera took the picture, only the
  camera can show.
- **missed**: a shot that was asked and not confirmed, with the box's reason, or a frame lost to
  layers that came and went between two polls (`layer-unseen`) and was never asked at all, or to
  a park the head made and came back from between two polls (`park-unseen`). How
  many frames that is depends on "every N layers", so the shot policy counts them, not this.
- **pictures off**: shots that were due while "Take pictures" was off, and so never asked.

**Per output** (0.4.0, his calls of 2026-12-09): a shot can go to a box and to the USB camera at
once, so it is counted for each output it went to as well: asked, and sent when that output
answered `ok` (`by_output`). A shot stays sent when any output fired; an output that did not, in a
shot that was sent, is counted as a miss of that output alone, with its reason (`partly_missed`,
`usb=slow`), so a second camera that keeps missing shows on the page. "Sent" means the output did
its part: only a camera on USB through CHDK confirms a saved picture (GUIDE section 8).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from layer_intervalometer.box_shot import SHOT_FIRED
from layer_intervalometer.print_tracker import PrintEnded, PrintEvent, PrintStarted
from layer_intervalometer.shot_policy import DueShot

RECENT_PRINTS_KEPT = 10

CONFIRMED_RESULT = "ok"
LAYER_UNSEEN = "layer-unseen"
# A park the macro made and returned from between two readings, so no picture was taken in it
# (since 0.1.0, with a macro that arms itself).
PARK_UNSEEN = "park-unseen"
# A box that answered for the shot and listed no output at all.
NO_OUTPUT = "no-output"
# The two counts kept per output (0.4.0).
ASKED = "asked"
SENT = "sent"


def missed_reason(shot_report: dict[str, Any]) -> str | None:
    """None when the box confirmed the shot; otherwise why it was missed, in one word or pair."""
    outcome = str(shot_report.get("outcome"))
    if outcome != SHOT_FIRED:
        return outcome
    outputs: dict[str, str] = shot_report.get("outputs") or {}
    if CONFIRMED_RESULT in outputs.values():
        return None
    return " ".join(f"{output}={result}" for output, result in sorted(outputs.items())) or NO_OUTPUT


@dataclass
class PrintShots:
    """One print as the record holds it."""

    filename: str
    started_at: float
    ended: str | None = None
    asked: int = 0
    confirmed: int = 0
    missed: dict[str, int] = field(default_factory=dict)
    pictures_off: int = 0
    last_shot: dict[str, Any] | None = None
    by_output: dict[str, dict[str, int]] = field(default_factory=dict)
    partly_missed: dict[str, int] = field(default_factory=dict)

    def miss(self, reason: str, count: int = 1) -> None:
        self.missed[reason] = self.missed.get(reason, 0) + count

    def count_outputs(self, outputs: dict[str, str], shot_sent: bool) -> None:
        """Each output a shot went to: asked, sent when `ok`, a partial miss when the shot was
        sent all the same."""
        for output, result in outputs.items():
            self.count_output(output, result, shot_sent)

    def count_output(self, output: str, result: str, shot_sent: bool) -> None:
        tally = self.by_output.setdefault(output, {ASKED: 0, SENT: 0})
        tally[ASKED] += 1
        if result == CONFIRMED_RESULT:
            tally[SENT] += 1
            return
        if shot_sent:
            pair = f"{output}={result}"
            self.partly_missed[pair] = self.partly_missed.get(pair, 0) + 1

    def as_report(self) -> dict[str, Any]:
        return {
            "filename": self.filename,
            "started_at": self.started_at,
            "ended": self.ended,
            "asked": self.asked,
            "confirmed": self.confirmed,
            "missed": dict(self.missed),
            "pictures_off": self.pictures_off,
            "last_shot": None if self.last_shot is None else dict(self.last_shot),
            "by_output": {output: dict(tally) for output, tally in self.by_output.items()},
            "partly_missed": dict(self.partly_missed),
        }


class ShotRecord:
    """The last few prints, newest last."""

    def __init__(
        self, prints_kept: int = RECENT_PRINTS_KEPT, restored: list[PrintShots] | None = None
    ) -> None:
        self.prints: deque[PrintShots] = deque(restored or [], maxlen=prints_kept)

    def event_seen(self, event: PrintEvent, seen_at: float) -> None:
        """What a print event changes in the record. Shots are recorded by `shot_taken`."""
        if isinstance(event, PrintStarted):
            self.prints.append(PrintShots(event.filename, seen_at))
            return
        if self.prints and isinstance(event, PrintEnded):
            self.prints[-1].ended = event.state

    def frames_unseen(self, count: int) -> None:
        """Frames lost to layers no poll saw, against the newest print."""
        if self.prints and count > 0:
            self.prints[-1].miss(LAYER_UNSEEN, count)

    def parks_unseen(self, count: int) -> None:
        """Parks made with no picture, against the newest print."""
        if self.prints and count > 0:
            self.prints[-1].miss(PARK_UNSEEN, count)

    def skipped_while_off(self) -> None:
        """A shot that was due while "Take pictures" was off, and so was never asked."""
        if self.prints:
            self.prints[-1].pictures_off += 1

    def shot_taken(self, due: DueShot, shot_report: dict[str, Any]) -> None:
        """One shot, against the newest print: a print's last frame comes after it has ended."""
        if not self.prints:
            return
        followed = self.prints[-1]
        reason = missed_reason(shot_report)
        followed.asked += 1
        if reason is None:
            followed.confirmed += 1
        else:
            followed.miss(reason)
        followed.count_outputs(dict(shot_report.get("outputs") or {}), shot_sent=reason is None)
        followed.last_shot = {
            "occasion": due.occasion,
            "layer": due.layer,
            "ending": due.ending,
            "shot": shot_report.get("shot"),
            "missed": reason,
        }

    def as_report(self) -> list[dict[str, Any]]:
        """Every print kept, newest first, as `/status` carries them."""
        return [followed.as_report() for followed in reversed(self.prints)]
