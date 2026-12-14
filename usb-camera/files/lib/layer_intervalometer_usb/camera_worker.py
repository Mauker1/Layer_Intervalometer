# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The one thread that owns the camera (DESIGN.md section 4.8).

gphoto2 is not used from two threads at once, so every camera call happens here. Between shots it
looks for a camera every few seconds while it has none. For a few seconds after each shot it reads
the camera's events, logging each new file against that shot; outside that window it leaves the
camera alone. Reading events all the time is where libgphoto2 crashed on the 1000D (DESIGN.md
section 4.8). A shot comes in as a job from another thread; the asker waits a bounded time for it:

Before each shot the worker checks that the camera is still on the USB port it was opened on. A
camera that left and came back is opened again, and the old handle is kept, never closed nor used
again: with the CHDK driver a call through it crashed the process (`gphoto_camera.py`).

Since 0.3.0 the same check also runs every few seconds between shots, outside the window after a
shot, so the worker knows whether a camera is there without a shot to find out: switched off,
asleep or unplugged, a camera leaves USB. Each change of camera, found or gone, is passed to
`news.camera` with the camera's model, or None, for the companion's `camera` answer
(`answers.py`). The check is gphoto2's detection, which lists USB devices and never talks to the
camera.

- `ok`: the camera accepted the trigger, or CHDK returned the saved path.
- `no-camera`: none was found, even when looked for at once.
- `slow`: the camera had not confirmed the shot by the deadline; the worker lets it finish.
- `busy`: the shot before is still running.
- `error-<reason>`: the camera failed; it is let go and looked for again.

Since 0.3.0 the worker also keeps the latest picture for the page (`latest_picture.py`): each
new file's thumbnail, read right after its shot has been answered, so it never holds a shot up,
and on request the latest shot's whole JPEG (`fetch_picture`), queued like a shot and refused
while one runs:

- `saved`: the picture is kept for the page.
- `no-picture`: no shot has made a file since the camera was opened.
- `raw-only`: the latest shot made no JPEG (a camera saving RAW alone).
- `no-camera`, `busy`, `slow`, `error-<reason>`: as for a shot.

Since 0.4.1 a camera with no card is told apart. A Canon with no card keeps each picture in its
own memory and names it there, `//capt0000.cr2`, rather than in a folder of a card,
`/store_00020001/DCIM/...` (a 1000D on Katana, 2026-12-11), and such a picture is lost. A new file
with no folder marks the camera as having no card: it is told to `news.card`, for the companion's
`card` answer, and every shot from then on is answered `no-card`, a miss, until a file lands on a
card again or the camera is opened again. The shot whose file showed it was answered before the
file arrived, and stays counted as sent. No thumbnail is asked of such a file: there is none.

Since 0.4.0 an error the worker did not expect is a fault (`fault_log.py`), passed to
`report_fault` with where it happened. One while firing or keeping a picture is that job's
`error-<name>`, as before. One between shots, looking for the camera, reading its events or keeping
a thumbnail, used to end the worker's thread, and with it every shot after: now it is reported and
the next round goes on, as the box waits out a fault in a round of its loop.

Since 0.4.2 a camera opened through libgphoto2's CHDK driver sends no pictures to the page. That
driver does not add a picture it has just taken to libgphoto2's list of the camera's files, so
the first file read after the camera is opened works and every later one fails with gphoto2-108,
file not found (a tester's ELPH 170 IS, 2026-12-13; the fix is offered to libgphoto2). Its
pictures are on its card as usual. So no thumbnail is asked of a CHDK camera's file, the whole
picture is answered `chdk-no-pictures`, and `news.pictures` is told, for the companion's
`sends-pictures` answer, when a camera is opened: `yes`, or `chdk-no-pictures`. The three things
told about the camera go to one listener, `CameraNews` (`SeenWriter` in `camera_process.py`).
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from layer_intervalometer_usb.camera import Camera, CameraError, OpenCamera
from layer_intervalometer_usb.fault_log import Fault, fault_of
from layer_intervalometer_usb.latest_picture import PictureShelf, is_jpeg_name

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

LOOK_INTERVAL_S = 5.0
# The 1000D's RAW file was reported about 1.4 s after the trigger (measured, 2026-12-01).
EVENT_WINDOW_S = 5.0
EVENT_WAIT_MS = 200
JOB_WAIT_S = 0.1
# A CHDK capture answers once the picture is saved: 4.5 to 6 s on a tester's ELPH 170 IS
# (2026-12-09), so a shorter wait answered `slow` for every saved picture. A camera that takes the
# trigger answers at once; only a slow one waits this long. The plugin waits 9 s for the companion
# (plugin 0.3.4, `box_shot.py`), which leaves it the margin.
FIRE_ANSWER_DEADLINE_S = 8.0

SHOT_OK = "ok"
NO_CAMERA = "no-camera"
NO_CARD = "no-card"
CARD_LOG_WORDS = {True: "has a card again", False: "has no card: the pictures are not kept"}
SLOW = "slow"
BUSY = "busy"
MODEL_UNKNOWN = "a camera"
PICTURE_SAVED = "saved"
NO_PICTURE = "no-picture"
RAW_ONLY = "raw-only"
NOT_KEPT = "not-kept"
PICTURES_SENT = "yes"
CHDK_NO_PICTURES = "chdk-no-pictures"
# Reading a whole JPEG off the card over USB: a few seconds for a large one.
PICTURE_DEADLINE_S = 25.0

# Told each error the worker caught and went on after.
ReportFault = Callable[[Fault], None]


class CameraNews(Protocol):
    """Who is told what the worker learns about its camera, each as it changes."""

    def camera(self, model: str | None) -> None:
        """The open camera's model, whenever the camera changes, or None when there is none."""

    def card(self, no_card: bool) -> None:
        """Whether the open camera has no card (True) or has one again (False)."""

    def pictures(self, pictures_word: str) -> None:
        """When a camera is opened: `yes`, it sends pictures to the page, or why it sends none."""


class NoOneListening:
    """The `CameraNews` of a worker nobody asks about its camera."""

    def camera(self, model: str | None) -> None:
        """Nobody to tell."""

    def card(self, no_card: bool) -> None:
        """Nobody to tell."""

    def pictures(self, pictures_word: str) -> None:
        """Nobody to tell."""


def pictures_word_of(camera: Camera) -> str:
    """`yes` for a camera that sends its pictures to the page, or the reason it sends none."""
    return CHDK_NO_PICTURES if camera.chdk else PICTURES_SENT


def is_in_camera_memory(camera_path: str) -> bool:
    """A file the camera named in its own memory, in no folder of a card: `//capt0000.cr2`."""
    return camera_path.lstrip("/").count("/") == 0


def no_one_to_tell(fault: Fault) -> None:
    """The `report_fault` of a worker nobody asks about its faults."""


def model_of(camera: Camera) -> str:
    return str(getattr(camera, "model", MODEL_UNKNOWN))


@dataclass
class FireJob:
    shot_number: int
    done: threading.Event = field(default_factory=threading.Event)
    result: str = SLOW


@dataclass
class PictureJob:
    """The page's ask for the latest shot's whole picture."""

    done: threading.Event = field(default_factory=threading.Event)
    result: str = SLOW


def place_of(job: FireJob | PictureJob) -> str:
    if isinstance(job, PictureJob):
        return "keeping the whole picture"
    return f"firing shot {job.shot_number}"


class CameraWorker:
    """The open camera, if any, the shot being fired, and the last shot for the file log."""

    def __init__(
        self,
        open_camera: OpenCamera,
        news: CameraNews | None = None,
        pictures: PictureShelf | None = None,
        report_fault: ReportFault = no_one_to_tell,
    ) -> None:
        self.open_camera = open_camera
        self.news: CameraNews = news or NoOneListening()
        self.pictures = pictures
        self.report_fault = report_fault
        self.no_card = False
        # The files the latest shot made, and a file named by the trigger whose thumbnail is due.
        self.latest_files: list[str] = []
        self.thumbnail_due: str | None = None
        self.camera: Camera | None = None
        # Handles of cameras that left USB: kept so that nothing ever closes or frees them.
        self.cameras_gone: list[Camera] = []
        self.last_look = -LOOK_INTERVAL_S
        self.last_shot: int | None = None
        self.events_until = 0.0
        self.jobs: queue.Queue[FireJob | PictureJob] = queue.Queue()
        self.lock = threading.Lock()
        self.shot_running = False
        self.stopping = threading.Event()

    def fire(self, shot_number: int, deadline_s: float = FIRE_ANSWER_DEADLINE_S) -> str:
        """Fire for one shot and say how it went. Called from the socket's threads."""
        with self.lock:
            if self.shot_running:
                return BUSY
            self.shot_running = True
        job = FireJob(shot_number)
        self.jobs.put(job)
        if not job.done.wait(deadline_s):
            _log.info(
                "shot %d: the camera had not confirmed the shot after %s s", shot_number, deadline_s
            )
        return job.result

    def fetch_picture(self, deadline_s: float = PICTURE_DEADLINE_S) -> str:
        """Keep the latest shot's whole JPEG for the page. Called from the socket's threads."""
        with self.lock:
            if self.shot_running:
                return BUSY
            self.shot_running = True
        job = PictureJob()
        self.jobs.put(job)
        job.done.wait(deadline_s)
        return job.result

    def run(self) -> None:
        """The thread's target: one step at a time until stopped."""
        while not self.stopping.is_set():
            self.step()
        self.drop_camera("the companion is stopping")

    def stop(self) -> None:
        self.stopping.set()

    def step(self) -> None:
        """Fire a waiting shot; otherwise look for a camera if due, or read events after a shot."""
        try:
            job = self.jobs.get(timeout=JOB_WAIT_S)
        except queue.Empty:
            self.waiting_out_a_fault("looking after the camera between shots", self.between_shots)
            return
        self.handle(job)

    def between_shots(self) -> None:
        self.look_if_due()
        self.read_events()

    def waiting_out_a_fault(self, place: str, work: Callable[[], None]) -> None:
        """Do the work; an error in it is reported, and the thread goes on to its next round."""
        try:
            work()
        except Exception as unexpected:  # one round failing must not end the thread
            _log.exception("%s failed", place)
            self.report_fault(fault_of(place, unexpected))

    def handle(self, job: FireJob | PictureJob) -> None:
        try:
            job.result = self.run_job(job)
        except Exception as unexpected:  # one job failing must not end the thread
            _log.exception("%s failed", job)
            self.report_fault(fault_of(place_of(job), unexpected))
            job.result = f"error-{type(unexpected).__name__}"
        finally:
            job.done.set()
            with self.lock:
                self.shot_running = False
        self.waiting_out_a_fault("keeping a thumbnail", self.keep_thumbnail_if_due)

    def run_job(self, job: FireJob | PictureJob) -> str:
        if isinstance(job, PictureJob):
            return self.keep_picture_now()
        return self.fire_now(job.shot_number)

    def fire_now(self, shot_number: int) -> str:
        if self.camera is not None and not self.camera.still_there():
            self.leave_camera_gone()
        if self.camera is None:
            self.look_now()
        camera = self.camera
        if camera is None:
            return NO_CAMERA
        try:
            captured_path = camera.trigger()
        except CameraError as trigger_error:
            self.drop_camera(f"shot {shot_number} failed: {trigger_error.reason}")
            return f"error-{trigger_error.reason}"
        self.last_shot = shot_number
        self.latest_files = []
        if captured_path is not None:
            self.events_until = 0.0
            _log.info("shot %d: %s is on the camera", shot_number, captured_path)
            self.note_new_file(captured_path)
            return NO_CARD if self.no_card else SHOT_OK
        self.events_until = time.monotonic() + EVENT_WINDOW_S
        _log.info("shot %d: the camera took the trigger", shot_number)
        return NO_CARD if self.no_card else SHOT_OK

    def note_new_file(self, camera_path: str) -> None:
        """A shot's new file: whether it shows a card or none, and its thumbnail when on a card."""
        self.latest_files.append(camera_path)
        on_card = not is_in_camera_memory(camera_path)
        if on_card == self.no_card:
            self.no_card = not on_card
            self.news.card(self.no_card)
            _log.info("the camera %s", CARD_LOG_WORDS[on_card])
        if on_card and self.camera is not None and not self.camera.chdk:
            self.thumbnail_due = camera_path

    def look_if_due(self) -> None:
        """No camera: look for one. A camera: check it is still there, outside a shot's window."""
        now = time.monotonic()
        if now - self.last_look < LOOK_INTERVAL_S:
            return
        if self.camera is None:
            self.look_now()
            return
        if now < self.events_until:
            return
        self.last_look = now
        if not self.camera.still_there():
            self.leave_camera_gone()
            self.look_now()

    def look_now(self) -> None:
        self.last_look = time.monotonic()
        try:
            self.camera = self.open_camera()
        except CameraError as open_error:
            _log.info("a camera was found but could not be opened: %s", open_error.reason)
            return
        if self.camera is not None:
            _log.info("camera opened: %s", model_of(self.camera))
            self.no_card = False
            self.news.camera(model_of(self.camera))
            self.news.pictures(pictures_word_of(self.camera))

    def read_events(self) -> None:
        """Read one event, only in the window after a shot."""
        camera = self.camera
        if camera is None or time.monotonic() >= self.events_until:
            return
        try:
            new_file = camera.next_file_added(EVENT_WAIT_MS)
        except CameraError as event_error:
            self.drop_camera(f"reading its events failed: {event_error.reason}")
            return
        if new_file is None:
            return
        _log.info("shot %s: %s is on the camera", self.last_shot, new_file)
        self.note_new_file(new_file)
        self.keep_thumbnail_if_due()

    def keep_thumbnail_if_due(self) -> None:
        due, self.thumbnail_due = self.thumbnail_due, None
        if due is not None:
            self.keep_thumbnail(due)

    def keep_thumbnail(self, camera_path: str) -> None:
        """The thumbnail of a new file, for the page; a failure costs the thumbnail alone."""
        camera = self.camera
        if camera is None or self.pictures is None:
            return
        try:
            thumbnail = camera.fetch(camera_path, whole=False)
        except CameraError as fetch_error:
            _log.info("the thumbnail of %s could not be read: %s", camera_path, fetch_error.reason)
            return
        self.pictures.keep_thumbnail(self.last_shot, camera_path, thumbnail)

    def latest_jpeg(self) -> tuple[str | None, str]:
        """The latest shot's JPEG on the card, or None and why there is none."""
        if self.camera is None or self.pictures is None:
            return None, NO_CAMERA
        if self.camera.chdk:
            return None, CHDK_NO_PICTURES
        if not self.latest_files:
            return None, NO_PICTURE
        jpegs = [path for path in self.latest_files if is_jpeg_name(path)]
        return (jpegs[-1], PICTURE_SAVED) if jpegs else (None, RAW_ONLY)

    def keep_picture_now(self) -> str:
        """The latest shot's JPEG, whole, kept for the page."""
        camera_path, why_not = self.latest_jpeg()
        if camera_path is None or self.camera is None or self.pictures is None:
            return why_not
        try:
            picture = self.camera.fetch(camera_path, whole=True)
        except CameraError as fetch_error:
            return f"error-{fetch_error.reason}"
        if not self.pictures.keep_picture(self.last_shot, camera_path, picture):
            return NOT_KEPT
        _log.info("shot %s: %s kept for the page", self.last_shot, camera_path)
        return PICTURE_SAVED

    def leave_camera_gone(self) -> None:
        """Forget a camera that left USB since it was opened, without touching its handle."""
        if self.camera is None:
            return
        self.cameras_gone.append(self.camera)
        self.camera = None
        self.news.camera(None)
        _log.info("camera let go: it left USB since it was opened (handle left untouched)")

    def drop_camera(self, why: str) -> None:
        if self.camera is None:
            return
        self.camera.close()
        self.camera = None
        self.news.camera(None)
        _log.info("camera let go: %s", why)
