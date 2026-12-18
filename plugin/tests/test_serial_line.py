# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading lines off a real port, from a pretend box that sends them in pieces."""

from __future__ import annotations

import errno
import os
import termios
import threading
import time
from collections.abc import Iterator

import pytest
from box_on_a_pty import BoxOnAPty
from layer_intervalometer import serial_line
from layer_intervalometer.serial_line import SerialLine


@pytest.fixture
def silent_box() -> Iterator[BoxOnAPty]:
    device = BoxOnAPty(lambda request_line: None)
    yield device
    device.close()


def send_later(box: BoxOnAPty, piece: bytes, after_s: float) -> None:
    """Write a piece as the box, a moment from now."""

    def write_it() -> None:
        time.sleep(after_s)
        os.write(box.controller, piece)

    threading.Thread(target=write_it, daemon=True).start()


def test_a_line_that_arrives_in_pieces_is_read_whole(silent_box: BoxOnAPty) -> None:
    # The S3's answer to `fire` came like this over USB on 2026-11-18, and was lost.
    line = SerialLine(silent_box.port_path)
    try:
        os.write(silent_box.controller, b"fir")
        send_later(silent_box, b"ed 1 bluetooth=ok\r\n", after_s=0.1)
        assert line.read_line(2.0) == "fired 1 bluetooth=ok"
    finally:
        line.close()


def test_a_line_still_unfinished_when_the_time_is_up_is_kept_for_the_next_read(
    silent_box: BoxOnAPty,
) -> None:
    line = SerialLine(silent_box.port_path)
    try:
        os.write(silent_box.controller, b"box layer-")
        assert line.read_line(0.2) is None
        os.write(silent_box.controller, b"intervalometer\r\n")
        assert line.read_line(1.0) == "box layer-intervalometer"
    finally:
        line.close()


def test_nothing_at_all_is_none_once_the_time_is_up(silent_box: BoxOnAPty) -> None:
    line = SerialLine(silent_box.port_path)
    try:
        started = time.monotonic()
        assert line.read_line(0.3) is None
        assert time.monotonic() - started >= 0.3
    finally:
        line.close()


def test_what_a_box_said_unasked_is_logged_before_it_is_cleared(
    silent_box: BoxOnAPty, caplog: pytest.LogCaptureFixture
) -> None:
    # On 2026-11-30 the traceback that ended a box's program was cleared before the next question
    # and lost. What is cleared now goes to the log first.
    line = SerialLine(silent_box.port_path)
    try:
        os.write(silent_box.controller, b"Traceback (most recent call last):\r\nOSError: 116\r\n")
        time.sleep(0.1)
        with caplog.at_level("INFO", logger="bespok3d.layer_intervalometer"):
            line.discard_input()
        assert "said, unasked:" in caplog.text
        assert "OSError: 116" in caplog.text
        assert line.read_line(0.1) is None
    finally:
        line.close()


def test_a_clear_with_nothing_waiting_logs_nothing(
    silent_box: BoxOnAPty, caplog: pytest.LogCaptureFixture
) -> None:
    line = SerialLine(silent_box.port_path)
    try:
        with caplog.at_level("INFO", logger="bespok3d.layer_intervalometer"):
            line.discard_input()
        assert "unasked" not in caplog.text
    finally:
        line.close()


def test_a_port_failing_under_termios_fails_with_an_os_error(
    silent_box: BoxOnAPty, monkeypatch: pytest.MonkeyPatch
) -> None:
    # termios.error is not an OSError: before 0.8.1 it got past every handler for a failing port.
    # Linux raises it for a flush on a box unplugged under the open port (2026-12-18); macOS does
    # not for a pseudo-terminal, so the failure is made here, the same on both.
    def failing_flush(_descriptor: int, _queue: int) -> None:
        raise termios.error(errno.EIO, "Input/output error")

    line = SerialLine(silent_box.port_path)
    try:
        monkeypatch.setattr(serial_line.termios, "tcflush", failing_flush)
        with pytest.raises(OSError) as failure:
            line.discard_input()
        assert failure.value.errno == errno.EIO
        assert silent_box.port_path in str(failure.value)
    finally:
        line.close()
