# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding the box and keeping an eye on it, on a thread of its own.

Every few seconds: with no box, look through the ports that may be spoken to and say hello on each
until one answers as a box; with a box, check its port is still there and, now and then, that it
still answers. A box that stops answering is closed and reported, never waited on: the ESP32-S3
first box was seen to stop answering on its own USB serial (DESIGN.md check 14).

What it found is kept as one snapshot, which the page reads through `/status`. A device is sent
nothing but `hello` until it has answered as a box (`box_finder.py`); a found box is also sent
`fire` when a shot is due: a layer of a print, the print's last frame, or the page's test shot.
The port is used by one of them at a time, under `line_lock`: a shot asked for during a recheck
waits for the recheck to end. Since box firmware 0.4.0 a found box is also asked `status` every
few seconds, and `forget` when the page asks (`box_radio.py`); since 0.0.27 a found box is
also asked `faults` every half minute, and `fault-trace` when the count goes up; each new fault
is kept in the history (`box_faults.py`, `fault_history.py`). The page's "Ask the box now" asks
at once. The USB camera companion's socket
is looked at after the serial ports and kept the same way (`box_finder.py`).

Since 0.2.1 a box plugged in after the companion was found still wins. While the companion is
held, the serial ports that may be a box are greeted whenever their list changes (a box plugged
in is answered at the next look) and at each recheck (for a box that was still starting the first
time); a box that answers takes the companion's place, which is let go. A port that answers
otherwise changes nothing: the companion stays, and so does what the page shows.

Since 0.0.20 each `fire` to a box on firmware 0.5.0 or later carries the outputs chosen on the
page (`output_choice.py`), read fresh from the settings for every shot, the test shot included.
With every output switched off nothing is sent, and the shot is answered `nothing-chosen`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from layer_intervalometer.box_faults import FaultsWatch
from layer_intervalometer.box_finder import (
    NO_BOX,
    BoxSearch,
    find_box,
    find_serial_box,
    greet_safely,
)
from layer_intervalometer.box_protocol import FOUND, NOT_ANSWERING, Greeting
from layer_intervalometer.box_radio import RadioWatch
from layer_intervalometer.box_reports import report_of, shot_report_of
from layer_intervalometer.box_shot import SHOT_NOT_ANSWERED, fire
from layer_intervalometer.descriptor_line import DescriptorLine
from layer_intervalometer.fault_history import FaultHistory
from layer_intervalometer.output_choice import NOTHING_CHOSEN
from layer_intervalometer.serial_devices import (
    SerialDevice,
    pinned_port_refusal,
    ports_to_try,
    serial_devices,
)
from layer_intervalometer.serial_line import SERIAL_SUPPORT_MISSING
from layer_intervalometer.socket_line import COMPANION_SOCKET_PATH

_log = logging.getLogger("bespok3d.layer_intervalometer")

LOOK_INTERVAL_S = 5.0
RECHECK_INTERVAL_S = 30.0

SERIAL_UNSUPPORTED = "serial-unsupported"
ASKED = "asked"

# The outputs a shot fires, given the found box's report: a list, or None for `fire <number>`.
OutputChoice = Callable[[dict[str, Any]], list[str] | None]


def every_output(box: dict[str, Any]) -> list[str] | None:
    """No choice: `fire <number>`, so the box fires everything it has."""
    return None


class BoxWatch:
    """The open box, if any, and what the last look found."""

    def __init__(
        self,
        by_id_directory: Path,
        pinned_port: str | None,
        companion_socket: str = COMPANION_SOCKET_PATH,
        output_choice: OutputChoice = every_output,
        fault_history: FaultHistory | None = None,
    ) -> None:
        self.by_id_directory = by_id_directory
        self.output_choice = output_choice
        self.pinned_port = pinned_port
        self.companion_socket = companion_socket
        self.lock = threading.Lock()
        self.line_lock = threading.Lock()
        self.line: DescriptorLine | None = None
        self.shots_asked = 0
        self.last_recheck = 0.0
        self.radio = RadioWatch()
        self.faults = FaultsWatch(fault_history or FaultHistory(None))
        self.box: dict[str, Any] = {"state": NO_BOX}
        self.devices: list[SerialDevice] = []
        self.ports_beside_companion: list[str] = []
        self.stopping = threading.Event()

    def snapshot(self) -> dict[str, Any]:
        """What `/status` reports. Safe to call from any thread."""
        with self.lock:
            box = dict(self.box)
            radio = self.radio.report()
            if radio is not None:
                box["radio"] = radio
            faults = self.faults.report()
            if faults is not None:
                box["faults"] = faults
            return {
                "box": box,
                "serial_devices": [
                    {"name": device.name, "kind": device.kind} for device in self.devices
                ],
                "pinned_port": self.pinned_port,
                "pinned_port_refused": pinned_port_refusal(self.pinned_port)
                if self.pinned_port
                else None,
            }

    def look_once(self) -> None:
        """One round: keep an eye on the open box, or look for one."""
        devices = serial_devices(self.by_id_directory)
        with self.lock:
            self.devices = devices
        if SERIAL_SUPPORT_MISSING is not None:
            self.report({"state": SERIAL_UNSUPPORTED, "detail": SERIAL_SUPPORT_MISSING})
            return
        with self.line_lock:
            self.look_with_the_line_held(devices)

    def look_with_the_line_held(self, devices: list[SerialDevice]) -> None:
        if self.line is None:
            self.look_for_box(devices)
            return
        if self.box_took_over_from_companion(devices):
            return
        self.check_open_box()

    def box_took_over_from_companion(self, devices: list[SerialDevice]) -> bool:
        """While the companion is held, a box answering on a serial port takes its place."""
        if not self.holds_the_companion():
            return False
        ports = ports_to_try(devices, self.pinned_port)
        ports_changed = ports != self.ports_beside_companion
        self.ports_beside_companion = ports
        if not ports or not (ports_changed or self.recheck_due()):
            return False
        search = find_serial_box(devices, self.pinned_port)
        if search.line is None:
            return False
        self.take_over_from_companion(search)
        return True

    def holds_the_companion(self) -> bool:
        return self.line is not None and self.line.port_path == self.companion_socket

    def recheck_due(self) -> bool:
        return time.monotonic() - self.last_recheck >= RECHECK_INTERVAL_S

    def take_over_from_companion(self, search: BoxSearch) -> None:
        _log.info("a box answered beside the USB camera companion: %s", search.report)
        self.let_go_of_line()
        self.line = search.line
        self.last_recheck = time.monotonic()
        self.report(search.report)

    def fire_test_shot(self) -> dict[str, Any]:
        """The page's button: fire once, now."""
        return self.fire_shot("test shot")

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        """Ask the found box to fire once, now. A box that does not answer is dropped.

        Shots are numbered from 1 per service run, whatever their occasion, so the box's answer
        to one shot is never taken for another's. The occasion is for the log alone.
        """
        if self.line is None:
            return {"outcome": NO_BOX}
        with self.line_lock:
            report = self.fire_with_the_line_held()
        _log.info("%s: %s", occasion, report)
        return report

    def fire_with_the_line_held(self) -> dict[str, Any]:
        line = self.line
        if line is None:
            return {"outcome": NO_BOX}
        found_box = self.found_box()
        chosen = self.output_choice(found_box)
        if chosen == []:
            return {"outcome": NOTHING_CHOSEN}
        self.shots_asked += 1
        shot = fire(line, self.shots_asked, chosen)
        if shot.outcome == SHOT_NOT_ANSWERED:
            silence = Greeting(NOT_ANSWERING, unexpected_lines=shot.unexpected_lines)
            self.drop_box(report_of(silence, line.port_path))
        return shot_report_of(shot)

    def forget_phones(self) -> dict[str, Any]:
        """The page's "Forget paired phones": the box drops every pairing, then says its state."""
        with self.line_lock:
            if self.line is None:
                return {"outcome": NO_BOX}
            return self.radio.forget_phones(self.line)

    def ask_faults_now(self) -> dict[str, Any]:
        """The page's "Ask the box now": its faults at once, and the history with them."""
        with self.line_lock:
            if self.line is None:
                return {"outcome": NO_BOX, **self.faults.history.report()}
            self.faults.look_now(self.line, self.found_box())
        return {"outcome": ASKED, "box_faults": self.faults.report(), **self.fault_history()}

    def fault_history(self) -> dict[str, Any]:
        return self.faults.history.report()

    def found_box(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.box)

    def look_for_box(self, devices: list[SerialDevice]) -> None:
        search = find_box(devices, self.pinned_port, self.companion_socket)
        if search.line is not None:
            self.line = search.line
            self.last_recheck = time.monotonic()
            self.ports_beside_companion = ports_to_try(devices, self.pinned_port)
        self.report(search.report)

    def check_open_box(self) -> None:
        line = self.line
        assert line is not None  # look_once only calls this with a box open
        if not Path(line.port_path).exists():
            self.drop_box({"state": NO_BOX, "detail": "the box's port went away"})
            return
        if not self.recheck_due():
            self.radio.look_if_due(line)
            self.faults.look_if_due(line, self.found_box())
            return
        self.last_recheck = time.monotonic()
        greeting = greet_safely(line)
        if greeting.outcome != FOUND:
            self.drop_box(report_of(greeting, line.port_path))

    def drop_box(self, report: dict[str, Any]) -> None:
        self.let_go_of_line()
        _log.info("box dropped: %s", report)
        self.report(report)

    def let_go_of_line(self) -> None:
        """Close the open line, if any, and forget what was asked of the box on it."""
        if self.line is not None:
            self.line.close()
            self.line = None
        self.radio.clear()
        self.faults.clear()

    def report(self, box_report: dict[str, Any]) -> None:
        with self.lock:
            self.box = box_report

    def run(self) -> None:
        """Look, then wait, until stopped. The thread's target."""
        while not self.stopping.is_set():
            self.look_once()
            self.stopping.wait(LOOK_INTERVAL_S)
        if self.line is not None:
            self.line.close()

    def stop(self) -> None:
        self.stopping.set()

