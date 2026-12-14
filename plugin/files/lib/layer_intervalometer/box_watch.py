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

Since 0.4.0 the box and the USB camera companion are held side by side, each on its own line and
under its own lock (his calls of 2026-12-09): a box no longer takes the companion's place, and
unplugging either leaves the other. Each shot goes to both at once, on two threads, with the same
number, so neither waits for the other (the companion can take 9 s for a camera through CHDK);
the two answers become one report, each output with its own result (`box_reports.py`). The
companion is fired unless `usb` is switched off on the outputs card (`output_choice.py`).
Rechecks and the radio are the box's alone; since 0.6.0 each has faults of its own. What the
page shows as "the box" is the box when one is found, else the companion; the companion is also
reported on its own, as `usb_camera`. (0.2.1 to 0.3.4: a box plugged in took the companion's
place.)

Since 0.5.0 a found companion is also asked `camera` every few seconds, and its answer, whether a
camera is open and which, goes into the companion's report as `camera` (`companion_camera.py`).
The page's "Show the whole picture" asks it `picture` (`latest_picture.py`); the pictures it
keeps are read by the server, not here.

Since 0.6.0 a found companion is asked `faults` every half minute too, and `fault-trace` when its
count goes up, as a box is (companion 0.4.0, `box_faults.py`). Its faults go into the same
history as the box's, marked by its board, `usb-camera`, and into its report as `faults`; the
page's "Ask now" asks both. An older companion answers `unknown`, and nothing is shown for it.

Since 0.0.20 each `fire` to a box on firmware 0.5.0 or later carries the outputs chosen on the
page (`output_choice.py`), read fresh from the settings for every shot, the test shot included.
With every output switched off nothing is sent, and the shot is answered `nothing-chosen`.

Since 0.7.0 the webcam is a third way to take the picture, held here beside the box and the
companion (`webcam_output.py`, set by the service's parts after the watch is built): read every
round for webcams plugged in, fired on its own thread beside the others when it is ticked, and
reported as `webcam`. With neither a box nor a companion, a webcam that can take a picture is
what the page shows as "the box" (board `webcam`), as the companion is.

Since 0.6.3 the companion's report also carries its `last_shot`: the number of the latest shot the
camera on USB took, and how many seconds ago. The page holds the small picture it shows to it, so a
picture left from an earlier shot is said to be one (a tester's report, 2026-12-13: the picture
stayed at the print's first shot while 22 were taken, and nothing on the page said so).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from layer_intervalometer.box_faults import FaultsWatch
from layer_intervalometer.box_finder import (
    NO_BOX,
    find_serial_box,
    greet_safely,
    try_line,
)
from layer_intervalometer.box_protocol import FOUND, NOT_ANSWERING, Greeting
from layer_intervalometer.box_question import ask_box
from layer_intervalometer.box_radio import RadioWatch
from layer_intervalometer.box_reports import (
    ShotPart,
    merged_shot_report,
    report_of,
    shot_report_of,
)
from layer_intervalometer.box_shot import SHOT_NOT_ANSWERED, fire
from layer_intervalometer.companion_camera import CameraOnUsbWatch
from layer_intervalometer.descriptor_line import DescriptorLine
from layer_intervalometer.fault_history import FaultHistory
from layer_intervalometer.latest_picture import PICTURE_REPLY_TIMEOUT_S, picture_in
from layer_intervalometer.output_choice import NOTHING_CHOSEN
from layer_intervalometer.serial_devices import (
    SerialDevice,
    pinned_port_refusal,
    serial_devices,
)
from layer_intervalometer.serial_line import SERIAL_SUPPORT_MISSING
from layer_intervalometer.socket_line import COMPANION_SOCKET_PATH, SocketLine
from layer_intervalometer.webcam_output import WEBCAM_OUTPUT, WebcamOutput

_log = logging.getLogger("bespok3d.layer_intervalometer")

LOOK_INTERVAL_S = 5.0
RECHECK_INTERVAL_S = 30.0

SERIAL_UNSUPPORTED = "serial-unsupported"
ASKED = "asked"
PICTURE_NOT_SUPPORTED = "not-supported"

# The outputs a shot fires, given the found box's report: a list, or None for `fire <number>`.
OutputChoice = Callable[[dict[str, Any]], list[str] | None]


# The companion's one output, and its ask for the latest whole picture.
USB_OUTPUT = "usb"
# What an output answers when it did its part: for the companion, the camera took the picture.
OUTPUT_DID_ITS_PART = "ok"
PICTURE_REQUEST = "picture"
# One device's firing for a shot, run on a thread of its own when both are fired.
Firing = Callable[[], ShotPart]


WEBCAM_BOARD = "webcam"


def never(*_unused: object) -> bool:
    return False


def every_output(box: dict[str, Any]) -> list[str] | None:
    """No choice: `fire <number>`, so the box fires everything it has."""
    return None


def fired_at_once(firings: list[Firing]) -> list[ShotPart]:
    """Run each firing, all at once on threads of their own; their parts in the same order."""
    if len(firings) == 1:
        return [firings[0]()]
    parts: list[ShotPart | None] = [None] * len(firings)
    threads = [
        threading.Thread(target=fill_part, args=(parts, place, firing), daemon=True)
        for place, firing in enumerate(firings)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return [part or ({"outcome": NO_BOX}, []) for part in parts]


def fill_part(parts: list[ShotPart | None], place: int, firing: Firing) -> None:
    parts[place] = firing()


class BoxWatch:
    """The open box and the open USB camera companion, if any, and what the last look found."""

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
        self.companion_lock = threading.Lock()
        self.companion_line: DescriptorLine | None = None
        self.shots_asked = 0
        self.last_recheck = 0.0
        self.last_companion_recheck = 0.0
        self.radio = RadioWatch()
        self.camera_on_usb = CameraOnUsbWatch()
        history = fault_history or FaultHistory(None)
        self.faults = FaultsWatch(history)
        self.companion_faults = FaultsWatch(history)
        self.box: dict[str, Any] = {"state": NO_BOX}
        self.usb_camera: dict[str, Any] | None = None
        # The latest shot the camera on USB took, and when (the monotonic clock).
        self.last_usb_shot: tuple[int, float] | None = None
        self.devices: list[SerialDevice] = []
        self.stopping = threading.Event()
        # The webcam and whether it is ticked, set by the service's parts (0.7.0); none in tests.
        self.webcam: WebcamOutput | None = None
        self.webcam_wanted: Callable[[], bool] = never

    def snapshot(self) -> dict[str, Any]:
        """What `/status` reports. Safe to call from any thread."""
        webcam = self.webcam_report()
        with self.lock:
            box = dict(self.box)
            radio = self.radio.report()
            if radio is not None:
                box["radio"] = radio
            faults = self.faults.report()
            if faults is not None:
                box["faults"] = faults
            usb_camera = with_camera(
                self.usb_camera, self.camera_on_usb.report(), self.companion_faults.report()
            )
            if usb_camera is not None and self.last_usb_shot is not None:
                usb_camera["last_shot"] = last_shot_report(self.last_usb_shot, time.monotonic())
            return {
                "box": shown_device(box, usb_camera, webcam_device(webcam)),
                "usb_camera": usb_camera,
                "webcam": webcam,
                "serial_devices": [
                    {"name": device.name, "kind": device.kind} for device in self.devices
                ],
                "pinned_port": self.pinned_port,
                "pinned_port_refused": pinned_port_refusal(self.pinned_port)
                if self.pinned_port
                else None,
            }

    def webcam_report(self) -> dict[str, Any] | None:
        return None if self.webcam is None else self.webcam.report()

    def look_once(self) -> None:
        """One round: keep an eye on the companion and the open box, or look for them."""
        devices = serial_devices(self.by_id_directory)
        with self.lock:
            self.devices = devices
        if self.webcam is not None:
            self.webcam.look_if_due()
        with self.companion_lock:
            self.look_after_companion()
        if SERIAL_SUPPORT_MISSING is not None:
            self.report({"state": SERIAL_UNSUPPORTED, "detail": SERIAL_SUPPORT_MISSING})
            return
        with self.line_lock:
            self.look_with_the_line_held(devices)

    def look_with_the_line_held(self, devices: list[SerialDevice]) -> None:
        if self.line is None:
            self.look_for_box(devices)
            return
        self.check_open_box()

    def recheck_due(self) -> bool:
        return time.monotonic() - self.last_recheck >= RECHECK_INTERVAL_S

    def fire_test_shot(self) -> dict[str, Any]:
        """The page's button: fire once, now."""
        return self.fire_shot("test shot")

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        """Fire the box and the USB camera once, now, at once. One that does not answer is dropped.

        Shots are numbered from 1 per service run, whatever their occasion, so an answer to one
        shot is never taken for another's; both devices get the same number. The occasion is for
        the log alone.
        """
        webcam = self.webcam if self.webcam is not None and self.webcam.available() else None
        if self.line is None and self.companion_line is None and webcam is None:
            return {"outcome": NO_BOX}
        chosen = self.output_choice(self.found_box())
        box_fires = self.line is not None and chosen != []
        camera_fires = (
            self.companion_line is not None and self.output_choice(self.found_camera()) != []
        )
        webcam_fires = webcam is not None and self.webcam_wanted()
        if not (box_fires or camera_fires or webcam_fires):
            return {"outcome": NOTHING_CHOSEN}
        with self.lock:
            self.shots_asked += 1
            shot_number = self.shots_asked
        firings: list[Firing] = []
        if box_fires:
            firings.append(partial(self.fire_box, shot_number, chosen))
        if camera_fires:
            firings.append(partial(self.fire_companion, shot_number))
        if webcam is not None and webcam_fires:
            firings.append(partial(webcam.fire, shot_number, occasion))
        report = merged_shot_report(shot_number, fired_at_once(firings))
        _log.info("%s: %s", occasion, report)
        return report

    def fire_box(self, shot_number: int, chosen: list[str] | None) -> ShotPart:
        asked = list(self.found_box().get("outputs", [])) if chosen is None else chosen
        with self.line_lock:
            line = self.line
            if line is None:
                return {"outcome": NO_BOX}, asked
            shot = fire(line, shot_number, chosen)
            if shot.outcome == SHOT_NOT_ANSWERED:
                silence = Greeting(NOT_ANSWERING, unexpected_lines=shot.unexpected_lines)
                self.drop_box(report_of(silence, line.port_path))
        return shot_report_of(shot), asked

    def fire_companion(self, shot_number: int) -> ShotPart:
        with self.companion_lock:
            line = self.companion_line
            if line is None:
                return {"outcome": NO_BOX}, [USB_OUTPUT]
            shot = fire(line, shot_number)
            if shot.outcome == SHOT_NOT_ANSWERED:
                silence = Greeting(NOT_ANSWERING, unexpected_lines=shot.unexpected_lines)
                self.drop_companion(report_of(silence, line.port_path))
        if shot.output_results.get(USB_OUTPUT) == OUTPUT_DID_ITS_PART:
            with self.lock:
                self.last_usb_shot = (shot_number, time.monotonic())
        return shot_report_of(shot), [USB_OUTPUT]

    def fetch_picture(self) -> dict[str, Any]:
        """The page's "Show the whole picture": the companion keeps the latest shot's JPEG."""
        with self.companion_lock:
            line = self.companion_line
            if line is None:
                return {"outcome": NO_BOX}
            result = ask_box(line, PICTURE_REQUEST, picture_in, PICTURE_REPLY_TIMEOUT_S)
        _log.info("whole picture asked for: %s", result)
        return {"outcome": result or PICTURE_NOT_SUPPORTED}

    def forget_phones(self) -> dict[str, Any]:
        """The page's "Forget paired phones": the box drops every pairing, then says its state."""
        with self.line_lock:
            if self.line is None:
                return {"outcome": NO_BOX}
            return self.radio.forget_phones(self.line)

    def ask_faults_now(self) -> dict[str, Any]:
        """The page's "Ask now": the box's and the companion's faults at once, with the history."""
        with self.line_lock:
            box_asked = self.line is not None
            if self.line is not None:
                self.faults.look_now(self.line, self.found_box())
        with self.companion_lock:
            companion_asked = self.companion_line is not None
            if self.companion_line is not None:
                self.companion_faults.look_now(self.companion_line, self.found_camera())
        if not (box_asked or companion_asked):
            return {"outcome": NO_BOX, **self.fault_history()}
        # Only what was asked is in the answer; None in it is one that does not tell its faults.
        answers = {
            "box_faults": (box_asked, self.faults.report),
            "usb_camera_faults": (companion_asked, self.companion_faults.report),
        }
        told = {key: report() for key, (asked, report) in answers.items() if asked}
        return {"outcome": ASKED, **told, **self.fault_history()}

    def fault_history(self) -> dict[str, Any]:
        return self.faults.history.report()

    def found_box(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.box)

    def found_camera(self) -> dict[str, Any]:
        with self.lock:
            return dict(self.usb_camera or {})

    def look_for_box(self, devices: list[SerialDevice]) -> None:
        search = find_serial_box(devices, self.pinned_port)
        if search.line is not None:
            self.line = search.line
            self.last_recheck = time.monotonic()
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

    def look_after_companion(self) -> None:
        """The companion: looked for while its socket is there, rechecked now and then."""
        if self.companion_line is None:
            self.look_for_companion()
            return
        self.check_companion()

    def look_for_companion(self) -> None:
        if not Path(self.companion_socket).exists():
            self.report_usb_camera(None)
            return
        search = try_line(self.companion_socket, SocketLine)
        self.companion_line = search.line
        self.last_companion_recheck = time.monotonic()
        self.report_usb_camera(search.report)
        if search.line is not None:
            self.camera_on_usb.look_if_due(search.line)
            self.companion_faults.look_if_due(search.line, self.found_camera())

    def check_companion(self) -> None:
        line = self.companion_line
        assert line is not None  # look_after_companion only calls this with the companion open
        if not Path(line.port_path).exists():
            self.drop_companion(None)
            return
        if time.monotonic() - self.last_companion_recheck < RECHECK_INTERVAL_S:
            self.camera_on_usb.look_if_due(line)
            self.companion_faults.look_if_due(line, self.found_camera())
            return
        self.last_companion_recheck = time.monotonic()
        greeting = greet_safely(line)
        if greeting.outcome != FOUND:
            self.drop_companion(report_of(greeting, line.port_path))

    def drop_box(self, report: dict[str, Any]) -> None:
        self.let_go_of_line()
        _log.info("box dropped: %s", report)
        self.report(report)

    def drop_companion(self, report: dict[str, Any] | None) -> None:
        """Let the companion go; None for the report when its socket is gone (it stopped)."""
        if self.companion_line is not None:
            self.companion_line.close()
            self.companion_line = None
        self.camera_on_usb.clear()
        self.companion_faults.clear()
        _log.info("USB camera companion dropped: %s", report or "its socket is gone")
        self.report_usb_camera(report)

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

    def report_usb_camera(self, companion_report: dict[str, Any] | None) -> None:
        with self.lock:
            self.usb_camera = companion_report

    def run(self) -> None:
        """Look, then wait, until stopped. The thread's target."""
        while not self.stopping.is_set():
            self.look_once()
            self.stopping.wait(LOOK_INTERVAL_S)
        for line in (self.line, self.companion_line):
            if line is not None:
                line.close()

    def stop(self) -> None:
        self.stopping.set()


def with_camera(
    usb_camera: dict[str, Any] | None,
    camera: dict[str, Any] | None,
    faults: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """The companion's report, with its camera when it said what it has open, and its faults
    when it told them."""
    if usb_camera is None:
        return None
    told = {"camera": camera, "faults": faults}
    return {**usb_camera, **{key: value for key, value in told.items() if value is not None}}


def last_shot_report(last_shot: tuple[int, float], now: float) -> dict[str, Any]:
    """The latest shot the camera on USB took, for the page: its number, and seconds since."""
    shot_number, taken_at = last_shot
    return {"shot": shot_number, "seconds_ago": round(now - taken_at, 1)}


def webcam_device(webcam: dict[str, Any] | None) -> dict[str, Any] | None:
    """The webcam as a device the page can show as "the box": found when it can take a picture,
    a webcam plugged in or a snapshot address chosen (0.7.0)."""
    if webcam is None or not (webcam["webcams"] or webcam["snapshot_url"]):
        return None
    return {"state": FOUND, "board": WEBCAM_BOARD, "outputs": [WEBCAM_OUTPUT]}


def shown_device(
    box: dict[str, Any],
    usb_camera: dict[str, Any] | None,
    webcam: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """What the page shows as "the box": the box when one is found; else the companion, when it is
    found or no box is there at all (a socket left by a stopped companion is then reported); else,
    since 0.7.0, the webcam when it can take a picture."""
    if box.get("state") == FOUND:
        return box
    companion_found = usb_camera is not None and usb_camera.get("state") == FOUND
    if webcam is not None and not companion_found:
        return webcam
    return box_or_companion(box, usb_camera)


def box_or_companion(box: dict[str, Any], usb_camera: dict[str, Any] | None) -> dict[str, Any]:
    """With no box found: the companion when it is found or no box is there at all."""
    if usb_camera is None:
        return box
    if usb_camera.get("state") == FOUND or box.get("state") == NO_BOX:
        return usb_camera
    return box
