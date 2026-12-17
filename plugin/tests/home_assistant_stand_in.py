# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend Home Assistant on loopback, for the tests of 0.7.4: it answers as his Home Assistant
(Core 2026.11.2) did on 2026-12-17 and records every request it was sent. Its token and entities
are fake."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FAKE_TOKEN = "fake-home-assistant-token-not-real"
PROTECT_ENTITY = "camera.workshop_g3_instant_high_resolution_channel"
STREAM_ENTITY = "camera.workshop_tapo_c100_hd"
# A Tapo C100's 1920 x 1080 in its frame header, as Home Assistant's Generic Camera gave it.
PICTURE = b"\xff\xd8\xff\xc0\x00\x11\x08\x04\x38\x07\x80\x01" + bytes(9) + b"\xff\xd9"
STATES = [
    {
        "entity_id": PROTECT_ENTITY,
        "state": "idle",
        "attributes": {"friendly_name": "G3 Instant High resolution channel"},
    },
    {"entity_id": STREAM_ENTITY, "state": "idle", "attributes": {}},
    {"entity_id": "light.workbench", "state": "on", "attributes": {"friendly_name": "Bench"}},
]


class HomeAssistantRecord:
    """Every request Home Assistant was sent: its path and the Authorization header."""

    def __init__(self) -> None:
        self.requests: list[tuple[str, str]] = []

    def paths(self) -> list[str]:
        return [path for path, _ in self.requests]


def home_assistant_handler(record: HomeAssistantRecord) -> type[BaseHTTPRequestHandler]:
    class HomeAssistantHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802  the name belongs to BaseHTTPRequestHandler
            authorization = self.headers.get("Authorization", "")
            record.requests.append((self.path, authorization))
            if authorization != "Bearer " + FAKE_TOKEN:
                self.answer(401, b"401: Unauthorized", "text/plain")
                return
            self.answer(*answer_for(self.path))

        def answer(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return HomeAssistantHandler


ANSWERS = {
    "/api/states": (200, json.dumps(STATES).encode(), "application/json"),
    f"/api/camera_proxy/{PROTECT_ENTITY}": (200, PICTURE, "image/jpeg"),
    f"/api/camera_proxy/{STREAM_ENTITY}": (200, PICTURE, "image/jpeg"),
}
NOT_FOUND = (404, b"404: Not Found", "text/plain")


def answer_for(path: str) -> tuple[int, bytes, str]:
    return ANSWERS.get(path, NOT_FOUND)


@contextmanager
def home_assistant() -> Iterator[tuple[str, HomeAssistantRecord]]:
    """Home Assistant's address and its record, for as long as the test runs."""
    record = HomeAssistantRecord()
    server = ThreadingHTTPServer(("127.0.0.1", 0), home_assistant_handler(record))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", record
    finally:
        server.shutdown()
        server.server_close()
