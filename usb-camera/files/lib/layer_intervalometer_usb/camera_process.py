# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The camera in a process of its own, started again when it dies (DESIGN.md section 4.8).

libgphoto2 is native code: on the Mac it once crashed inside its Canon driver, and a crash there
ends the whole process, which no Python can catch. So the camera worker runs in a child process,
and the companion itself, which holds the socket Layer Intervalometer speaks to, only passes each
shot to it over a pipe and reads the answer. When the child dies the shot in hand is answered
`error-camera-crashed`, the exit code is logged, and a new child is started, no sooner than a few
seconds after the last start so a camera that crashes it every time cannot make it spin.

Each request carries a number of its own, so a late answer to an earlier request is never taken
for the current one, even when Layer Intervalometer sends the same shot number twice.

The child is started with `spawn`, a fresh interpreter, never `fork`: the companion has threads,
and forking a process with threads can leave the child holding a lock nobody will release.

Since 0.3.0 the child also writes the open camera's model, or nothing, into a small block of
memory it shares with the companion (`SeenWriter`), whenever the camera changes. The companion
reads it to answer `camera` at once, even while a shot holds the pipe; with no child running it
reads as no camera. A request on the pipe is `(number, kind, argument)`: `fire` with the shot
number, or `picture` (the latest shot's whole JPEG for the page, `latest_picture.py`).

Since 0.4.0 the companion keeps a fault log (`fault_log.py`). The child ending without being
asked is a fault, with its exit code and the signal that ended it. An error the child's camera
worker caught is sent up the pipe as a `Fault` record, between the answers, whenever it happens;
the companion notes it when it reads the pipe for an answer, and every second besides, so a fault
between shots is counted within a second. Sends from the child's two threads share a lock.

Since 0.4.2 the block also says when the open camera sends no pictures to the page, a camera on
libgphoto2's CHDK driver (`camera_worker.py`), with a mark of its own beside the no-card mark.
"""

from __future__ import annotations

import ctypes
import logging
import multiprocessing
import os
import signal
import threading
import time
from collections.abc import Callable
from functools import partial
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from multiprocessing.sharedctypes import SynchronizedString

from layer_intervalometer_usb.camera_worker import (
    CHDK_NO_PICTURES,
    FIRE_ANSWER_DEADLINE_S,
    PICTURE_DEADLINE_S,
    PICTURES_SENT,
    SLOW,
    CameraWorker,
)
from layer_intervalometer_usb.fault_log import Fault, FaultLog
from layer_intervalometer_usb.gphoto_camera import open_first_usb_camera
from layer_intervalometer_usb.latest_picture import PictureShelf
from layer_intervalometer_usb.service_log import start_logging

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

CRASHED = "error-camera-crashed"
RESTARTING = "error-camera-restarting"
# The child answers within its own deadline; this is the margin for the pipe and a busy printer.
REPLY_MARGIN_S = 0.3
FIRE = "fire"
PICTURE = "picture"
RESTART_GAP_S = 5.0
WATCH_INTERVAL_S = 1.0
STOP_WAIT_S = 3.0

# Room for a camera's model name in the shared block; a longer name is cut short.
MODEL_BYTES = 128

# The child's target, given the child's end of the pipe and the shared block for the camera's
# model. Module level, so `spawn` can find it.
ChildTarget = Callable[[Connection, SynchronizedString], None]


# Since 0.4.1 the block also says when the open camera has no card: this mark after the model.
NO_CARD_MARK = "\x1fno-card"
# Since 0.4.2, when the open camera sends no pictures to the page because it is on CHDK.
CHDK_MARK = "\x1fchdk"


def write_seen(
    seen: SynchronizedString, model: str | None, no_card: bool = False, chdk: bool = False
) -> None:
    """The camera's model into the shared block, with its marks; nothing for no camera."""
    marks = {CHDK_MARK: chdk, NO_CARD_MARK: no_card}
    marked = "".join(mark for mark, applies in marks.items() if model and applies)
    model_room = MODEL_BYTES - 1 - len(marked)
    seen.value = (model or "").encode("ascii", errors="replace")[:model_room] + marked.encode(
        "ascii"
    )


def seen_text(seen: SynchronizedString) -> str:
    return seen.value.decode("ascii", errors="replace")


def read_seen(seen: SynchronizedString) -> str | None:
    model = seen_text(seen).split(NO_CARD_MARK[0])[0]
    return model or None


def read_card(seen: SynchronizedString) -> bool | None:
    """Whether the open camera has a card: True, False when it showed it has none, None with no
    camera."""
    if read_seen(seen) is None:
        return None
    return NO_CARD_MARK not in seen_text(seen)


def read_pictures(seen: SynchronizedString) -> str | None:
    """Whether the open camera sends pictures to the page: `yes`, `chdk-no-pictures`, or None
    with no camera."""
    if read_seen(seen) is None:
        return None
    return CHDK_NO_PICTURES if CHDK_MARK in seen_text(seen) else PICTURES_SENT


class SeenWriter:
    """The child's side of the block, the worker's `CameraNews`: the camera's model, whether it
    has a card and whether it sends pictures, kept together, as the worker tells them one at a
    time."""

    def __init__(self, seen: SynchronizedString) -> None:
        self.seen = seen
        self.model: str | None = None
        self.no_card = False
        self.chdk = False

    def camera(self, model: str | None) -> None:
        self.model, self.no_card, self.chdk = model, False, False
        self.write()

    def card(self, no_card: bool) -> None:
        self.no_card = no_card
        self.write()

    def pictures(self, pictures_word: str) -> None:
        self.chdk = pictures_word == CHDK_NO_PICTURES
        self.write()

    def write(self) -> None:
        write_seen(self.seen, self.model, self.no_card, self.chdk)


def send_up(connection: Connection, send_lock: threading.Lock, message: object) -> None:
    """One message to the companion: an answer or a fault. The child's threads take turns."""
    with send_lock:
        connection.send(message)


def serve_camera(
    connection: Connection, seen: SynchronizedString, *, profile: str | None = None
) -> None:
    """The camera process: a camera worker, and the pipe's requests passed to it one by one."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # a Ctrl-C is the companion's to handle
    if profile is not None:
        os.environ["XDG_CONFIG_HOME"] = profile
    start_logging()
    reply = partial(send_up, connection, threading.Lock())
    writer = SeenWriter(seen)
    worker = CameraWorker(open_first_usb_camera, writer, PictureShelf(), report_fault=reply)
    camera_thread = threading.Thread(target=worker.run, name="camera", daemon=True)
    camera_thread.start()
    while True:
        try:
            request_number, kind, argument = connection.recv()
        except EOFError:
            break
        result = worker.fetch_picture() if kind == PICTURE else worker.fire(argument)
        reply((request_number, result))
    worker.stop()
    camera_thread.join(timeout=STOP_WAIT_S)


def how_it_ended(exit_code: int | None) -> str:
    """The child's end in words: its exit code, and the signal's name when a signal ended it."""
    if exit_code is None or exit_code >= 0:
        return f"exit code {exit_code}"
    try:
        signal_name = signal.Signals(-exit_code).name
    except ValueError:
        return f"exit code {exit_code}"
    return f"exit code {exit_code}, {signal_name}"


class CameraProcess:
    """The child process, its end of the pipe, and when it was last started."""

    def __init__(
        self,
        child_target: ChildTarget = serve_camera,
        reply_timeout_s: float = FIRE_ANSWER_DEADLINE_S + REPLY_MARGIN_S,
        restart_gap_s: float = RESTART_GAP_S,
        faults: FaultLog | None = None,
    ) -> None:
        self.child_target = child_target
        self.faults = faults or FaultLog()
        self.reply_timeout_s = reply_timeout_s
        self.restart_gap_s = restart_gap_s
        self.context = multiprocessing.get_context("spawn")
        self.seen = self.context.Array(ctypes.c_char, MODEL_BYTES)
        self.lock = threading.Lock()
        self.child: BaseProcess | None = None
        self.connection: Connection | None = None
        self.last_start = -restart_gap_s
        self.request_number = 0
        self.stopping = threading.Event()

    def fire(self, shot_number: int) -> str:
        """Pass one shot to the camera process and return its result word."""
        return self.ask(FIRE, shot_number, self.reply_timeout_s)

    def fetch_picture(self) -> str:
        """Ask the camera process to keep the latest shot's whole JPEG for the page."""
        return self.ask(PICTURE, None, PICTURE_DEADLINE_S + REPLY_MARGIN_S)

    def ask(self, kind: str, argument: int | None, reply_timeout_s: float) -> str:
        with self.lock:
            connection = self.running_connection()
            if connection is None:
                return RESTARTING
            self.request_number += 1
            try:
                connection.send((self.request_number, kind, argument))
            except OSError:
                self.note_ended()
                return CRASHED
            return self.reply_to(connection, self.request_number, reply_timeout_s)

    def reply_to(self, connection: Connection, request_number: int, reply_timeout_s: float) -> str:
        deadline = time.monotonic() + reply_timeout_s
        while (remaining_s := deadline - time.monotonic()) > 0:
            try:
                if not connection.poll(remaining_s):
                    break
                message = connection.recv()
            except (EOFError, OSError):
                self.note_ended()
                return CRASHED
            if isinstance(message, Fault):
                self.faults.note(message)
                continue
            answered_number, result = message
            if answered_number == request_number:
                return str(result)
        if not self.child_alive():
            self.note_ended()
            return CRASHED
        return SLOW

    def camera_model(self) -> str | None:
        """The model of the camera the child has open, or None. Never waits for the pipe."""
        if not self.child_alive():
            return None
        return read_seen(self.seen)

    def camera_card(self) -> bool | None:
        """Whether the open camera has a card, as the child last saw; None with no camera."""
        if not self.child_alive():
            return None
        return read_card(self.seen)

    def camera_pictures(self) -> str | None:
        """Whether the open camera sends pictures to the page, as the child last saw; None with
        no camera."""
        if not self.child_alive():
            return None
        return read_pictures(self.seen)

    def child_alive(self) -> bool:
        return self.child is not None and self.child.is_alive()

    def running_connection(self) -> Connection | None:
        """The pipe to a live child, starting one if none runs and the gap has passed."""
        if self.child_alive():
            return self.connection
        self.note_ended()
        if time.monotonic() - self.last_start < self.restart_gap_s:
            return None
        self.start_child()
        return self.connection

    def start_child(self) -> None:
        own_end, child_end = self.context.Pipe()
        write_seen(self.seen, None)
        child = self.context.Process(
            target=self.child_target, args=(child_end, self.seen), name="camera", daemon=True
        )
        child.start()
        child_end.close()
        self.child, self.connection, self.last_start = child, own_end, time.monotonic()
        _log.info("camera process started (pid %s)", child.pid)

    def note_ended(self) -> None:
        """Forget a child that has ended, saying how it ended."""
        child, connection = self.child, self.connection
        if child is None:
            return
        child.join(timeout=STOP_WAIT_S)
        write_seen(self.seen, None)
        _log.info("camera process ended (exit code %s)", child.exitcode)
        self.faults.note(Fault(f"the camera process ended, {how_it_ended(child.exitcode)}"))
        if connection is not None:
            connection.close()
        self.child, self.connection = None, None

    def watch(self) -> None:
        """Keep a child running, so the camera is open before the first shot. A thread's target."""
        while not self.stopping.is_set():
            with self.lock:
                self.running_connection()
                self.read_faults()
            self.stopping.wait(WATCH_INTERVAL_S)

    def read_faults(self) -> None:
        """Note the faults the child sent while no request waited; an answer too late is dropped."""
        connection = self.connection
        try:
            while connection is not None and connection.poll(0):
                message = connection.recv()
                if isinstance(message, Fault):
                    self.faults.note(message)
        except (EOFError, OSError):
            self.note_ended()

    def stop(self) -> None:
        """Close the pipe, which ends the child; end it outright if it does not go."""
        self.stopping.set()
        with self.lock:
            child, connection = self.child, self.connection
            self.child, self.connection = None, None
        if connection is not None:
            connection.close()
        if child is None:
            return
        child.join(timeout=STOP_WAIT_S)
        if child.is_alive():
            child.terminate()
            child.join(timeout=STOP_WAIT_S)
