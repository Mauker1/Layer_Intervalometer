# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend USB camera companion on a Unix socket, answering as the real one does.

The socket lives in a short directory of its own under /tmp: a Unix socket's path is limited to
about a hundred bytes, and pytest's own temporary paths can be longer than that.
"""

from __future__ import annotations

import shutil
import socket
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path

COMPANION_HELLO_ANSWER = "box layer-intervalometer 0.0.1 board=usb-camera outputs=usb"


def answer_as_the_companion(request_line: str) -> str:
    if request_line == "hello":
        return COMPANION_HELLO_ANSWER
    words = request_line.split()
    if len(words) == 2 and words[0] == "fire":
        return f"fired {words[1]} usb=ok"
    return "unknown"


class CompanionOnASocket:
    """Accepts connections one after another and answers each line it is sent."""

    def __init__(self, answer_for: Callable[[str], str] = answer_as_the_companion) -> None:
        self.answer_for = answer_for
        self.directory = Path(tempfile.mkdtemp(prefix="li-", dir="/tmp"))
        self.socket_path = str(self.directory / "usb.sock")
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.listener.bind(self.socket_path)
        self.listener.listen(1)
        self.listener.settimeout(0.05)
        self.heard: list[str] = []
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        while not self.stopping.is_set():
            try:
                connection, _ = self.listener.accept()
            except (TimeoutError, OSError):
                continue
            self.answer_connection(connection)

    def answer_connection(self, connection: socket.socket) -> None:
        connection.settimeout(0.05)
        received = b""
        with connection:
            while not self.stopping.is_set():
                try:
                    chunk = connection.recv(256)
                except TimeoutError:
                    continue
                if not chunk:
                    return
                received += chunk
                while b"\n" in received:
                    line, received = received.split(b"\n", 1)
                    request_line = line.decode("ascii")
                    self.heard.append(request_line)
                    connection.sendall(self.answer_for(request_line).encode() + b"\n")

    def close(self) -> None:
        self.stopping.set()
        self.thread.join(timeout=2)
        self.listener.close()
        shutil.rmtree(self.directory, ignore_errors=True)
