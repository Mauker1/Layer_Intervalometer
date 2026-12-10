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
memory it shares with the companion (`CameraSeen`), whenever the camera changes. The companion
reads it to answer `camera` at once, even while a shot holds the pipe; with no child running it
reads as no camera. A request on the pipe is `(number, kind, argument)`: `fire` with the shot
number, or `picture` (the latest shot's whole JPEG for the page, `latest_picture.py`).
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
    FIRE_ANSWER_DEADLINE_S,
    PICTURE_DEADLINE_S,
    SLOW,
    CameraWorker,
)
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


def write_seen(seen: SynchronizedString, model: str | None) -> None:
    """The camera's model into the shared block, or nothing for no camera."""
    seen.value = (model or "").encode("ascii", errors="replace")[: MODEL_BYTES - 1]


def read_seen(seen: SynchronizedString) -> str | None:
    model = seen.value.decode("ascii", errors="replace")
    return model or None


def serve_camera(
    connection: Connection, seen: SynchronizedString, *, profile: str | None = None
) -> None:
    """The camera process: a camera worker, and the pipe's requests passed to it one by one."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # a Ctrl-C is the companion's to handle
    if profile is not None:
        os.environ["XDG_CONFIG_HOME"] = profile
    start_logging()
    worker = CameraWorker(open_first_usb_camera, partial(write_seen, seen), PictureShelf())
    camera_thread = threading.Thread(target=worker.run, name="camera", daemon=True)
    camera_thread.start()
    while True:
        try:
            request_number, kind, argument = connection.recv()
        except EOFError:
            break
        result = worker.fetch_picture() if kind == PICTURE else worker.fire(argument)
        connection.send((request_number, result))
    worker.stop()
    camera_thread.join(timeout=STOP_WAIT_S)


class CameraProcess:
    """The child process, its end of the pipe, and when it was last started."""

    def __init__(
        self,
        child_target: ChildTarget = serve_camera,
        reply_timeout_s: float = FIRE_ANSWER_DEADLINE_S + REPLY_MARGIN_S,
        restart_gap_s: float = RESTART_GAP_S,
    ) -> None:
        self.child_target = child_target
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
                answered_number, result = connection.recv()
            except (EOFError, OSError):
                self.note_ended()
                return CRASHED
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
        if connection is not None:
            connection.close()
        self.child, self.connection = None, None

    def watch(self) -> None:
        """Keep a child running, so the camera is open before the first shot. A thread's target."""
        while not self.stopping.is_set():
            with self.lock:
                self.running_connection()
            self.stopping.wait(WATCH_INTERVAL_S)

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
