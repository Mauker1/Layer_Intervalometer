# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Following the print and firing for it, on a thread of its own.

Each round reads `print_stats` from Moonraker (once a second while a print is followed, every few
seconds otherwise, DESIGN.md 4.4) and hands it to the tracker. Every event goes to the shot policy
and to the print clock of "time during a print" (`print_clock.py`), which is also asked once a
round whether a picture by time is due. A due shot is asked of the box, through the shot spacing
that keeps the minimum gap, only while "Take pictures" is on; one due while it is off is counted.
With no box the shots are still asked for and recorded as missed. With a record file, the record
is written after every event and read back at start.

A reading that carries no status (Moonraker unreachable, Klipper not ready) changes nothing: a
print is never taken as ended because the printer could not be asked. A print that went from
printing to standby is checked against Moonraker's job history before its ending is recorded
(`job_history.py`).

Since 0.0.15 a video of a chosen length is turned into every N layers for the print at hand
(`video_length.py`), from the layer count the slicer gave Klipper.

Since 0.0.14 a due layer or time picture may become a park (`parked_shots.py`, DESIGN.md 4.10):
each round first asks whether a park has happened (or will not), and polls faster while one is
armed, so the picture lands inside the macro's wait. Since 0.0.17 the end frame may be parked
too, on the top layer, for the End G-code's call. Since 0.3.0 each round also holds the macro's
`park_for_builtin` to the print, so the printer's own timelapse frames are parked as well.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from layer_intervalometer.clocks import SYSTEM_CLOCKS, Clocks
from layer_intervalometer.follower_reports import occasion_of, reading_report
from layer_intervalometer.interval_clock import IntervalClock
from layer_intervalometer.job_history import EndingLookup, known_ending, no_lookup
from layer_intervalometer.moonraker import MoonrakerReading
from layer_intervalometer.parked_shots import ParkedShots
from layer_intervalometer.print_clock import print_clock_heard
from layer_intervalometer.print_status import PRINTING, PrintStatus
from layer_intervalometer.print_tracker import (
    LayerReached,
    PrintEnded,
    PrintEvent,
    PrintStarted,
    PrintTracker,
)
from layer_intervalometer.setting_checks import BY_TIME
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.shot_policy import (
    NO_SHOT,
    TIME_SHOT,
    DueShot,
    ShotDecision,
    shot_decision,
)
from layer_intervalometer.shot_record import ShotRecord
from layer_intervalometer.shot_record_file import record_from_file, write_record
from layer_intervalometer.video_length import plan_for_print, settings_in_force

_log = logging.getLogger("bespok3d.layer_intervalometer")

FOLLOWING_POLL_S = 1.0
# While a park is armed: the picture has to land inside the macro's wait (1.5 s by default).
PARKED_POLL_S = 0.25
IDLE_POLL_S = 5.0

NOT_ASKED_YET = "not-asked-yet"


class ShotTaker(Protocol):
    """Whatever fires the camera: the box watch, or a test's stand-in."""

    def fire_shot(self, occasion: str) -> dict[str, Any]: ...


class PrintFollower:
    """The tracker, the record, and the last reading, kept between rounds."""

    def __init__(
        self,
        read_status: Callable[[], MoonrakerReading],
        box: ShotTaker,
        settings: Callable[[], IntervalometerSettings],
        record_file: Path | None = None,
        clocks: Clocks = SYSTEM_CLOCKS,
    ) -> None:
        self.read_status = read_status
        self.box = box
        self.settings = settings
        self.record_file = record_file
        self.clocks = clocks
        # Asks Moonraker's history how a print ended when the readings could not tell; none
        # until the service sets it (`service_parts.py`), so a test follower asks nothing.
        self.look_up_ending: EndingLookup = no_lookup
        self.tracker = PrintTracker()
        self.parked = ParkedShots()
        self.print_clock = IntervalClock()
        self.record = ShotRecord()
        self.record_problem: str | None = None
        if record_file is not None:
            self.record, self.record_problem = record_from_file(record_file)
        self.lock = threading.Lock()
        self.reading = MoonrakerReading(None, NOT_ASKED_YET)
        self.stopping = threading.Event()

    def follow_once(self) -> float:
        """One round. Returns how long to wait before the next."""
        reading = self.read_status()
        with self.lock:
            self.reading = reading
        for parked_due in self.parked.round(reading, self.settings()):
            self.take(parked_due)
            self.note_parks_unseen()
            self.save_record()
        if reading.status is not None:
            for event in self.tracker.update(reading.status):
                self.act_on(known_ending(event, self.record, self.look_up_ending))
            self.time_round(reading.status)
        return self.next_poll_s()

    def next_poll_s(self) -> float:
        if self.parked.armed:
            return PARKED_POLL_S
        return FOLLOWING_POLL_S if self.tracker.active else IDLE_POLL_S

    def total_layers(self) -> int | None:
        status = self.reading.status
        return None if status is None else status.total_layer

    def act_on(self, event: PrintEvent) -> None:
        # A video length is every N layers by the time the shot policy sees it.
        settings = settings_in_force(self.settings(), self.total_layers())
        print_clock_heard(self.print_clock, event, settings.print_interval_s)
        if isinstance(event, PrintStarted):
            self.parked.print_started(self.reading.park_macro)
        if isinstance(event, PrintEnded):
            self.parked.print_ended()
        with self.lock:
            self.record.event_seen(event, self.clocks.wall())
        self.act_on_decision(self.decision_for(event, settings), settings)
        if isinstance(event, LayerReached):
            self.arm_final_park(event.layer, settings)

    def decision_for(self, event: PrintEvent, settings: IntervalometerSettings) -> ShotDecision:
        """The policy's decision, less the end frame when the end frame was already parked."""
        if isinstance(event, PrintEnded) and self.parked.final_frame_taken:
            return NO_SHOT
        return shot_decision(event, settings)

    def arm_final_park(self, layer: int, settings: IntervalometerSettings) -> None:
        """On the top layer, park the end frame too (`parked_shots.py`), when it is wanted."""
        total = self.total_layers()
        if total is None or layer < total:
            return
        wanted = settings.take_pictures and settings.park_for_shots and settings.frame_at_print_end
        if wanted:
            self.parked.arm_final(total, self.reading.park_macro, settings)

    def time_round(self, status: PrintStatus) -> None:
        """Ask the print clock; in time mode, a picture when it says one is due."""
        settings = self.settings()
        printing = status.state == PRINTING
        now = self.clocks.monotonic()
        due_by_time = self.print_clock.tick(now, printing, settings.print_interval_s)
        if not due_by_time or settings.shot_mode != BY_TIME:
            return
        due = DueShot(TIME_SHOT, layer=status.current_layer)
        self.act_on_decision(ShotDecision(due), settings)

    def act_on_decision(self, decision: ShotDecision, settings: IntervalometerSettings) -> None:
        with self.lock:
            self.note(decision, settings)
        if settings.take_pictures and decision.due is not None:
            due_now = self.parked.route(decision.due, self.reading.park_macro, settings)
            if due_now is not None:
                self.take(due_now)
        self.save_record()

    def note(self, decision: ShotDecision, settings: IntervalometerSettings) -> None:
        """What a decision adds to the record before any shot is taken. Under the lock.

        A layer no reading saw costs no frame while the macro arms itself: it parks at that layer
        all the same, and a park with no picture is counted on its own (`note_parks_unseen`).
        A shot due while pictures are off is counted as such, and only then: until 0.6.0 every
        due layer was counted there too once the macro armed itself, pictures on or not.
        """
        if not settings.take_pictures:
            if decision.due is not None:
                self.record.skipped_while_off()
            return
        if not self.parked.covers_every_due_layer:
            self.record.frames_unseen(decision.frames_unseen)

    def note_parks_unseen(self) -> None:
        unseen = self.parked.take_parks_unseen()
        if unseen:
            with self.lock:
                self.record.parks_unseen(unseen)

    def take(self, due: DueShot) -> None:
        # Not under the lock: a shot can take two seconds, or the minimum gap, and the page
        # reads meanwhile.
        shot_report = self.box.fire_shot(occasion_of(due))
        with self.lock:
            self.record.shot_taken(due, shot_report)

    def save_record(self) -> None:
        if self.record_file is None:
            return
        with self.lock:
            problem = write_record(self.record_file, self.record)
            if problem is not None and problem != self.record_problem:
                _log.warning("shot record not saved: %s", problem)
            self.record_problem = problem

    def followed_print(self) -> tuple[str, float] | None:
        """The print being followed, its file's name and when it was seen to start; None between
        prints. For the webcam's folder (0.7.0). Safe to call from any thread."""
        with self.lock:
            if not self.tracker.active or not self.record.prints:
                return None
            newest = self.record.prints[-1]
            return None if newest.ended else (newest.filename, newest.started_at)

    def snapshot(self) -> dict[str, Any]:
        """What `/status` reports about the print. Safe to call from any thread."""
        plan = plan_for_print(self.settings(), self.total_layers())
        with self.lock:
            return {
                **reading_report(self.reading),
                "video_plan": None if plan is None else plan.as_report(),
                "prints": self.record.as_report(),
                "record_problem": self.record_problem,
                "parking": self.parked.report(),
                "builtin_timelapse": self.parked.builtin_report(),
            }

    def run(self) -> None:
        """Follow, then wait, until stopped. The thread's target."""
        while not self.stopping.is_set():
            self.stopping.wait(self.follow_once())

    def stop(self) -> None:
        self.stopping.set()
