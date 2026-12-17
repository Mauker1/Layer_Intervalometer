# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam as an output, fired beside a box and the camera on USB (since 0.7.0).

His calls, 2026-12-14 (DESIGN.md section 4.11): the webcam lives in the plugin, standard library
only, and a picture comes one of three ways, decided again at every shot:

1. **A camera's console or a snapshot address chosen on the page**: always asked, and no webcam
   is opened. Since 0.8.0 a UniFi Protect camera, asked of its console with the key kept apart
   (`protect_source.py`), or a camera Home Assistant knows, asked with its token kept apart
   (`home_assistant_source.py`); otherwise a camera on the network, or the snapshot of whatever
   streams the webcam.
2. **The webcam itself, when no program streams it**: one frame taken in a process of its own
   (`webcam_frame.py`).
3. **A webcam another program streams** (the kernel answers EBUSY): its snapshot, when that
   program is one we know (`webcam_owner.py`); otherwise the shot is missed (`webcam-busy`) and
   the page names the program and asks for its snapshot address. Since 0.7.3 a program we know is
   remembered, and while it still holds the webcam the next shot asks its snapshot at once,
   without opening the webcam first (about 0.36 s a shot, recorded on The Engineer).

The webcam is never fought for: nothing here stops or restarts another program. The picture is
kept on the printer (`webcam_pictures.py`), a folder per print. A shot answers as a box's output
does, `webcam=ok` or the reason it missed, so the shot record counts it with the others.

Since 0.8.0 how long the last picture took to come back is reported too: a camera Home Assistant
reads from a stream answers after about 2.5 s (DESIGN.md 4.12), longer than the park's default
wait, and the page says so beside the park's wait (his pick, 2026-12-17).
"""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from layer_intervalometer.box_shot import SHOT_FIRED
from layer_intervalometer.free_running_timer import TIMER_SHOT
from layer_intervalometer.jpeg_size import jpeg_size
from layer_intervalometer.network_camera import ConsoleCamera, ConsoleSource
from layer_intervalometer.shot_spacing import TEST_SHOT
from layer_intervalometer.webcam_frame import BUSY as FRAME_BUSY
from layer_intervalometer.webcam_nodes import WebcamNode, is_webcam, webcam_nodes
from layer_intervalometer.webcam_owner import WebcamOwner, still_holds, webcam_owner
from layer_intervalometer.webcam_pictures import (
    TEST_SHOTS_FOLDER,
    DiskFullError,
    WebcamPictures,
    print_folder_name,
    timer_folder_name,
)
from layer_intervalometer.webcam_snapshot import SnapshotError, fresh_snapshot_bytes

_log = logging.getLogger("bespok3d.layer_intervalometer")

WEBCAM_OUTPUT = "webcam"
OUTPUT_OK = "ok"
NO_WEBCAM = "no-webcam"
WEBCAM_BUSY = "webcam-busy"
DISK_FULL = "disk-full"
SLOW = "slow"
FRAME_SCRIPT = Path(__file__).with_name("webcam_frame.py")
# Opening takes a quarter second and the frame half a second (2026-12-14); a hung driver, longer.
FRAME_PROCESS_TIMEOUT_S = 10.0
JPEG_START = b"\xff\xd8"
LOOK_INTERVAL_S = 5.0

# The print being followed, as its file's name and its start, or None between prints.
CurrentPrint = Callable[[], tuple[str, float] | None]
# One frame from a webcam no program streams: the JPEG, or the word that says why there is none.
TakeFrame = Callable[[str], bytes | str]


def no_print() -> tuple[str, float] | None:
    return None


def frame_by_process(node: str) -> bytes | str:
    """Run `webcam_frame.py` for one frame, ended when it takes too long."""
    try:
        finished = subprocess.run(  # noqa: S603  our own script, the node checked as a webcam
            [sys.executable, "-I", str(FRAME_SCRIPT), node],
            capture_output=True,
            timeout=FRAME_PROCESS_TIMEOUT_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return SLOW
    except OSError:
        return "error-frame-process"
    if finished.stdout.startswith(JPEG_START):
        return finished.stdout
    word = finished.stdout.decode("ascii", errors="replace").strip()
    return word or f"error-frame-process-{finished.returncode}"


def latest_report(pictures: WebcamPictures) -> dict[str, Any] | None:
    latest = pictures.latest
    return None if latest is None else latest.as_report()


class WebcamOutput:
    """The webcams found, where the last picture came from, and the pictures kept."""

    def __init__(
        self,
        pictures: WebcamPictures,
        snapshot_url: Callable[[], str],
        current_print: CurrentPrint = no_print,
        take_frame: TakeFrame = frame_by_process,
        find_nodes: Callable[[], list[WebcamNode]] = webcam_nodes,
    ) -> None:
        self.pictures = pictures
        self.snapshot_url = snapshot_url
        self.current_print = current_print
        self.take_frame = take_frame
        self.find_nodes = find_nodes
        # The camera consoles a camera can be chosen from on the page (0.8.0): UniFi Protect and
        # Home Assistant, set by the service's parts after the webcam is built, as the webcam
        # itself is on the box watch; none in most tests.
        self.consoles: tuple[ConsoleSource, ...] = ()
        self.lock = threading.Lock()
        self.nodes: list[WebcamNode] = []
        self.owner: WebcamOwner | None = None
        self.owner_node = ""
        self.last_source = ""
        self.last_result = ""
        # The last picture's width and height (0.8.0): a console's picture is the size it gives.
        self.last_size: tuple[int, int] | None = None
        # How long the last picture took to come back, in seconds (0.8.0), whatever its source.
        self.last_answer_s: float | None = None
        self.last_look = -LOOK_INTERVAL_S

    def look_if_due(self) -> None:
        """Read which webcams are plugged in, every few seconds. Opens nothing."""
        if time.monotonic() - self.last_look < LOOK_INTERVAL_S:
            return
        self.last_look = time.monotonic()
        nodes = self.find_nodes()
        with self.lock:
            self.nodes = nodes

    def available(self) -> bool:
        """Whether a shot can be asked of it: a webcam plugged in, or an address chosen."""
        with self.lock:
            chosen = bool(self.snapshot_url()) or self.chosen_console() is not None
            return bool(self.nodes) or chosen

    def report(self) -> dict[str, Any]:
        with self.lock:
            return {
                "webcams": [node.as_report() for node in self.nodes],
                "snapshot_url": self.snapshot_url(),
                "owner": None if self.owner is None else self.owner.as_report(),
                "last_source": self.last_source,
                "last_result": self.last_result,
                "last_size": None if self.last_size is None else list(self.last_size),
                "last_answer_s": self.last_answer_s,
                "latest": latest_report(self.pictures),
                "folders": self.pictures.folders(),
                "free_bytes": self.pictures.free_bytes(),
                "network_camera": self.console_report(),
                # Whether each console has its secret set (never the secret), so the page can say
                # so for the kind chosen on it before the outputs are saved.
                "console_keys": {console.kind: console.key.is_set() for console in self.consoles},
            }

    def chosen_console(self) -> tuple[ConsoleSource, ConsoleCamera] | None:
        """The console and camera the settings choose (0.8.0), or None."""
        for console in self.consoles:
            camera = console.chosen()
            if camera is not None:
                return console, camera
        return None

    def console_report(self) -> dict[str, Any] | None:
        """What the page may know of the console chosen, or of the first one when none is."""
        chosen = self.chosen_console()
        if chosen is not None:
            return chosen[0].report()
        return self.consoles[0].report() if self.consoles else None

    def fire(self, shot_number: int, occasion: str) -> tuple[dict[str, Any], list[str]]:
        """One picture for the shot, kept; the shot's part as a box's output would answer it."""
        result = self.picture_for_shot(shot_number, occasion)
        with self.lock:
            self.last_result = result
        report = {"outcome": SHOT_FIRED, "shot": shot_number, "outputs": {WEBCAM_OUTPUT: result}}
        return report, [WEBCAM_OUTPUT]

    def picture_for_shot(self, shot_number: int, occasion: str) -> str:
        asked_at = time.monotonic()
        picture = self.picture_from_a_source()
        if isinstance(picture, str):
            _log.info("%s: webcam missed: %s", occasion, picture)
            return picture
        with self.lock:
            self.last_size = jpeg_size(picture)
            self.last_answer_s = round(time.monotonic() - asked_at, 2)
        try:
            kept = self.pictures.keep(self.folder_for(occasion), shot_number, picture)
        except DiskFullError:
            return DISK_FULL
        except OSError as failure:
            _log.info("%s: the webcam's picture could not be kept: %s", occasion, failure)
            return "error-not-kept"
        _log.info("%s: webcam picture %s/%s", occasion, kept.folder, kept.file_name)
        return OUTPUT_OK

    def picture_from_a_source(self) -> bytes | str:
        """The picture, from the chosen console or address, or the webcam; or why there is none."""
        chosen = self.chosen_console()
        if chosen is not None:
            return self.picture_from_a_console(*chosen)
        chosen_url = self.snapshot_url()
        if chosen_url:
            return self.snapshot_from(chosen_url, "chosen snapshot")
        with self.lock:
            node = self.nodes[0].node if self.nodes else None
        if node is None or not is_webcam(node):
            return NO_WEBCAM
        return self.picture_from_the_webcam(node)

    def picture_from_a_console(self, console: ConsoleSource, camera: ConsoleCamera) -> bytes | str:
        """Asked once: Protect's picture is at most about 0.7 s old, Home Assistant's never
        older than the ask (DESIGN.md 4.12)."""
        with self.lock:
            self.last_source = console.label
        return console.picture(camera)

    def picture_from_the_webcam(self, node: str) -> bytes | str:
        known = self.owner_still_streaming(node)
        if known is not None and known.snapshot_url is not None:
            return self.snapshot_from(known.snapshot_url, f"{known.program}'s snapshot")
        frame = self.take_frame(node)
        if frame != FRAME_BUSY:
            self.note_source("webcam", None, node)
            return frame
        owner = webcam_owner(node)
        self.note_source("busy", owner, node)
        if owner is None or owner.snapshot_url is None:
            return WEBCAM_BUSY
        return self.snapshot_from(owner.snapshot_url, f"{owner.program}'s snapshot")

    def snapshot_from(self, snapshot_url: str, source: str) -> bytes | str:
        with self.lock:
            self.last_source = source
        try:
            return fresh_snapshot_bytes(snapshot_url)
        except SnapshotError as failure:
            return failure.reason

    def owner_still_streaming(self, node: str) -> WebcamOwner | None:
        """The program found streaming this webcam at an earlier shot, if it still holds it."""
        with self.lock:
            owner = self.owner if self.owner_node == node else None
        return owner if owner is not None and still_holds(owner, node) else None

    def note_source(self, source: str, owner: WebcamOwner | None, node: str) -> None:
        with self.lock:
            self.last_source = source
            self.owner = owner
            self.owner_node = node

    def folder_for(self, occasion: str) -> str:
        """The folder a shot's picture goes in: the test shots, the timer's day, or the print."""
        if occasion == TEST_SHOT:
            return TEST_SHOTS_FOLDER
        followed = self.current_print()
        if followed is None or occasion == TIMER_SHOT:
            return timer_folder_name(time.time())
        return print_folder_name(*followed)
