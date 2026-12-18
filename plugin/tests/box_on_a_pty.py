# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend box on a pseudo-terminal, so the service opens a real port and speaks to it.

The service's side opens the pseudo-terminal's name like any serial port; this side reads what
the service wrote and answers with whatever the test chose. A pseudo-terminal takes the same raw
mode and speed settings a USB serial port does, so the service code under test is the real code.
"""

from __future__ import annotations

import os
import select
import threading
import time
from collections.abc import Callable

BOX_HELLO_ANSWER = "box layer-intervalometer 0.1.0 board=esp32-s3 outputs=bluetooth"


def answer_as_a_box(request_line: str) -> str | None:
    """What the S3's box program answers: its hello line, a shot sent to the phone, or `unknown`."""
    if request_line == "hello":
        return BOX_HELLO_ANSWER
    words = request_line.split()
    if len(words) == 2 and words[0] == "fire":
        return f"fired {words[1]} bluetooth=ok"
    return "unknown"


# How long a box answering in pieces waits between them: long enough that the service's first
# read can only see the first piece.
PIECE_GAP_S = 0.1


class BoxOnAPty:
    """Answers each line the service writes with what `answer_for` returns (None: silence).

    `in_pieces` sends each answer in two writes with a pause between, the way a real USB serial
    port can deliver it. A pseudo-terminal otherwise hands over a whole line at once, which is
    how a service that read only once passed every test and lost the S3's answers.
    """

    def __init__(
        self,
        answer_for: Callable[[str], str | None] = answer_as_a_box,
        in_pieces: bool = False,
    ) -> None:
        self.answer_for = answer_for
        self.in_pieces = in_pieces
        self.controller, self.port_side = os.openpty()
        self.port_path = os.ttyname(self.port_side)
        self.heard: list[str] = []
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        received = b""
        while not self.stopping.is_set():
            readable, _, _ = select.select([self.controller], [], [], 0.05)
            if not readable:
                continue
            try:
                received += os.read(self.controller, 256)
            except OSError:
                return
            while b"\n" in received:
                line, received = received.split(b"\n", 1)
                self.answer(line.decode("ascii").strip("\r"))

    def answer(self, request_line: str) -> None:
        self.heard.append(request_line)
        answer_line = self.answer_for(request_line)
        if answer_line is None:
            return
        answer = answer_line.encode("ascii") + b"\r\n"
        if not self.in_pieces:
            os.write(self.controller, answer)
            return
        os.write(self.controller, answer[:3])
        time.sleep(PIECE_GAP_S)
        os.write(self.controller, answer[3:])

    def unplug(self) -> None:
        """The box goes away while the service holds its port open, as a USB box pulled out does.

        The port's name stays (the service's own descriptor keeps it), but every use of that
        descriptor now fails with EIO: what a box unplugged and plugged back looks like to it.
        """
        self.stopping.set()
        self.thread.join(timeout=2)
        os.close(self.controller)
        self.controller = -1

    def close(self) -> None:
        self.stopping.set()
        self.thread.join(timeout=2)
        if self.controller != -1:
            os.close(self.controller)
        os.close(self.port_side)
