# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pretend camera processes, for the companion's supervision of a real child process.

Module level, so a `spawn` child can import them by name, as it imports the real one.
"""

from __future__ import annotations

import os
import signal
import time
from collections.abc import Callable
from multiprocessing.connection import Connection
from multiprocessing.sharedctypes import SynchronizedString

from layer_intervalometer_usb.camera_process import write_seen
from layer_intervalometer_usb.fault_log import Fault


def answer_ok(connection: Connection, seen: SynchronizedString) -> None:
    serve(connection, lambda shot_number: "ok")


def a_camera_is_open(connection: Connection, seen: SynchronizedString) -> None:
    write_seen(seen, "Nikon DSC D7000")
    serve(connection, lambda shot_number: "ok")


def crash_on_shot_one(connection: Connection, seen: SynchronizedString) -> None:
    """Dies outright, without a word, on shot 1 only, as when libgphoto2 crashed on the Mac.

    SIGKILL rather than the SIGSEGV of the real crash: on a Mac every SIGSEGV writes a crash
    report and shows a dialog, and the supervisor treats any death the same way.
    """

    def fire(shot_number: int) -> str:
        if shot_number == 1:
            os.kill(os.getpid(), signal.SIGKILL)
        return "ok"

    serve(connection, fire)


def a_fault_before_each_answer(connection: Connection, seen: SynchronizedString) -> None:
    """Sends a fault up the pipe, then the answer, as the camera worker does after an error."""

    def fire(shot_number: int) -> str:
        connection.send(Fault(f"firing shot {shot_number}", "RuntimeError", "Traceback ..."))
        return "error-RuntimeError"

    serve(connection, fire)


def a_fault_between_shots(connection: Connection, seen: SynchronizedString) -> None:
    """Sends a fault up the pipe with no request waiting, then answers shots as usual."""
    connection.send(Fault("looking after the camera between shots", "RuntimeError", None))
    serve(connection, lambda shot_number: "ok")


def answer_late(connection: Connection, seen: SynchronizedString) -> None:
    def fire(shot_number: int) -> str:
        time.sleep(0.6)
        return f"late-{shot_number}"

    serve(connection, fire)


def serve(connection: Connection, fire: Callable[[int], str]) -> None:
    while True:
        try:
            request_number, _kind, shot_number = connection.recv()
        except EOFError:
            return
        connection.send((request_number, fire(shot_number)))
