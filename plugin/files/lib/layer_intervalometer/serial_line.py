# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A serial port as lines of text, on the standard library alone.

The port is opened raw at 115200 baud (the speed means nothing on USB, but the box's own console
is set to it) and never as the controlling terminal. Reading and writing lines is
`descriptor_line.py`'s, shared with the USB camera companion's socket.

`termios` and `tty` are part of the standard library on Linux and macOS, but whether the printer's
Python carries them is check 1 of DESIGN.md section 8. If it does not, SERIAL_SUPPORT_MISSING says
why, and the service goes on serving its page and says so there, instead of failing to start.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager

from layer_intervalometer.descriptor_line import DescriptorLine

try:
    import termios
    import tty
except ImportError as missing:  # pragma: no cover - only on a Python built without them
    SERIAL_SUPPORT_MISSING: str | None = f"this Python has no serial support ({missing})"
else:
    SERIAL_SUPPORT_MISSING = None


class SerialLine(DescriptorLine):
    """One open serial port."""

    def __init__(self, port_path: str) -> None:
        descriptor = os.open(port_path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            with port_failures_as_os_errors(port_path):
                set_raw_at_115200(descriptor)
        except Exception:
            os.close(descriptor)
            raise
        super().__init__(port_path, descriptor)

    def forget_pending_input(self) -> None:
        with port_failures_as_os_errors(self.port_path):
            termios.tcflush(self.descriptor, termios.TCIFLUSH)


@contextmanager
def port_failures_as_os_errors(port_path: str) -> Iterator[None]:
    """A port that fails under `termios` raises OSError, as it does under `os.read` and `os.write`.

    `termios.error` is not an OSError, so every `except OSError` that turns a failing port into a
    box that did not answer let it through. A box unplugged and plugged back under the same by-id
    name leaves the open descriptor dead, and on 2026-12-18 its flush raised `termios.error`
    (EIO): the test shot was answered 502, and the box watch and the print follower threads
    stopped, so the print took no more pictures until the service was restarted.
    """
    try:
        yield
    except termios.error as port_failure:
        error_number, message = port_failure.args
        raise OSError(error_number, f"{port_path}: {message}") from port_failure




def set_raw_at_115200(descriptor: int) -> None:
    tty.setraw(descriptor)
    attributes = termios.tcgetattr(descriptor)
    attributes[2] |= termios.CLOCAL | termios.CREAD
    attributes[4] = termios.B115200
    attributes[5] = termios.B115200
    termios.tcsetattr(descriptor, termios.TCSANOW, attributes)
