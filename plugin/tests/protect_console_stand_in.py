# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend UniFi Protect console on loopback, for the tests of 0.7.4: it answers as Protect
7.4.114 did on 2026-12-15 and records every request it was sent. Its key and ids are fake."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_KEY = "fake-protect-key-not-real"
FULL_HD_CAMERA = "6628aaaa0000000000000001"
SMALL_ONLY_CAMERA = "6628aaaa0000000000000002"
# A third-party camera adopted into Protect whose console has no picture of it (2026-12-15).
PICTURELESS_CAMERA = "6628aaaa0000000000000003"
# A G4 Bullet's size in its frame header, so the size read from it can be checked (0.7.4).
PICTURE = b"\xff\xd8\xff\xc0\x00\x11\x08\x05\xe8\x0a\x80\x01" + bytes(9) + b"\xff\xd9"
SMALL_PICTURE = b"\xff\xd8a small console picture"
FULL_HD_REFUSAL = b'{"error":"Camera does not support full HD snapshot","name":"BAD_REQUEST"}'
UNEXPECTED_ERROR = b'{"error":"Unexpected error","name":"UNKNOWN_ERROR"}'
CAMERAS = [
    {"id": FULL_HD_CAMERA, "name": "Workshop", "state": "CONNECTED"},
    {"id": SMALL_ONLY_CAMERA, "name": "Front door", "state": "CONNECTED"},
]
API = "/proxy/protect/integration/v1"


class ConsoleRecord:
    """Every request the console was sent: its path and the key it carried."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str]] = []

    def paths(self) -> list[str]:
        return [path for path, _ in self.requests]


def console_handler(record: ConsoleRecord) -> type[BaseHTTPRequestHandler]:
    class ConsoleHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802  the name belongs to BaseHTTPRequestHandler
            record.requests.append((self.path, self.headers.get("X-API-KEY", "")))
            if self.headers.get("X-API-KEY") != FAKE_KEY:
                self.answer(401, b'{"error":"Unauthorized"}', "application/json")
                return
            self.answer(*answer_for(self.path))

        def answer(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return ConsoleHandler


ANSWERS = {
    f"{API}/cameras": (200, json.dumps(CAMERAS).encode(), "application/json"),
    f"{API}/cameras/{SMALL_ONLY_CAMERA}/snapshot?highQuality=true": (
        400,
        FULL_HD_REFUSAL,
        "application/json; charset=utf-8",
    ),
    f"{API}/cameras/{SMALL_ONLY_CAMERA}/snapshot": (200, SMALL_PICTURE, "image/jpeg"),
    f"{API}/cameras/{FULL_HD_CAMERA}/snapshot?highQuality=true": (200, PICTURE, "image/jpeg"),
    f"{API}/cameras/{FULL_HD_CAMERA}/snapshot": (200, PICTURE, "image/jpeg"),
    f"{API}/cameras/{PICTURELESS_CAMERA}/snapshot?highQuality=true": (
        400,
        FULL_HD_REFUSAL,
        "application/json; charset=utf-8",
    ),
    f"{API}/cameras/{PICTURELESS_CAMERA}/snapshot": (
        500,
        UNEXPECTED_ERROR,
        "application/json; charset=utf-8",
    ),
}
NOT_FOUND = (404, b'{"error":"Not found"}', "application/json")


def answer_for(path: str) -> tuple[int, bytes, str]:
    return ANSWERS.get(path, NOT_FOUND)


@contextmanager
def protect_console() -> Iterator[tuple[str, ConsoleRecord]]:
    """The console's address and its record, for as long as the test runs."""
    record = ConsoleRecord()
    server = ThreadingHTTPServer(("127.0.0.1", 0), console_handler(record))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", record
    finally:
        server.shutdown()
        server.server_close()
