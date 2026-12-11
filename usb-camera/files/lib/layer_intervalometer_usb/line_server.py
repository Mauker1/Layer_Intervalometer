# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Unix socket Layer Intervalometer speaks to, one line in, one line out.

The path is the same constant in the plugin (`socket_line.py`), and a test holds the two together.
A socket file left by a companion that stopped without cleaning up is replaced; one that still
answers belongs to a companion already running, and this one refuses to start rather than take
its place.
"""

from __future__ import annotations

import logging
import os
import socket
import socketserver
from pathlib import Path

from layer_intervalometer_usb.answers import (
    CameraModel,
    FetchPicture,
    FireCamera,
    answer_to,
    no_pictures,
)
from layer_intervalometer_usb.fault_log import FaultLog, fault_of

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

# The same constant is in the plugin. /tmp is the one place both the U1's root and the Ender's
# user can write, and the socket is gone after a reboot anyway.
SOCKET_PATH = "/tmp/layer-intervalometer-usb.sock"
LIVE_CHECK_TIMEOUT_S = 0.5
# What a fault's place quotes of the line being answered, as the box does (`fault_log.py` there).
QUOTED_REQUEST_CHARACTERS = 40


class CompanionAlreadyRunningError(Exception):
    """Another companion answers on the socket already."""


class LineHandler(socketserver.StreamRequestHandler):
    """One connection: answer every line until the other end closes it."""

    server: LineServer

    def handle(self) -> None:
        for raw_line in self.rfile:
            request_line = raw_line.decode("ascii", errors="replace").strip()
            if not request_line:
                continue
            answer_line = self.server.answer(request_line)
            self.wfile.write(answer_line.encode("ascii", errors="replace") + b"\n")


class LineServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(
        self,
        socket_path: str,
        fire_camera: FireCamera,
        camera_model: CameraModel,
        fetch_picture: FetchPicture = no_pictures,
        faults: FaultLog | None = None,
    ) -> None:
        self.fire_camera = fire_camera
        self.camera_model = camera_model
        self.fetch_picture = fetch_picture
        self.faults = faults or FaultLog()
        self.socket_path = socket_path
        clear_stale_socket(socket_path)
        super().__init__(socket_path, LineHandler)

    def answer(self, request_line: str) -> str:
        """Exactly one line back, even when answering raised, which is counted as a fault."""
        try:
            return answer_to(
                request_line, self.fire_camera, self.camera_model, self.fetch_picture, self.faults
            )
        except Exception as unexpected:
            _log.exception("answering %r failed", request_line)
            place = f"answering {request_line[:QUOTED_REQUEST_CHARACTERS]!r}"
            self.faults.note(fault_of(place, unexpected))
            return f"error {type(unexpected).__name__}"

    def server_close(self) -> None:
        super().server_close()
        Path(self.socket_path).unlink(missing_ok=True)


def clear_stale_socket(socket_path: str) -> None:
    """Remove a socket file nobody answers on; refuse when somebody does."""
    if not os.path.exists(socket_path):
        return
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    probe.settimeout(LIVE_CHECK_TIMEOUT_S)
    try:
        probe.connect(socket_path)
    except OSError:
        _log.info("removing a socket left behind: %s", socket_path)
        Path(socket_path).unlink()
        return
    finally:
        probe.close()
    raise CompanionAlreadyRunningError(f"a companion already answers on {socket_path}")
