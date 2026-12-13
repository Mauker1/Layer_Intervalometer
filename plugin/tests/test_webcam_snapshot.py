# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture from a snapshot address, and Moonraker's list of them (0.7.0)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from layer_intervalometer.webcam_snapshot import (
    SnapshotError,
    full_address,
    snapshot_bytes,
    snapshot_sources_in,
)

PICTURE = b"\xff\xd8a snapshot\xff\xd9"


class SnapshotServer(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802  the name belongs to BaseHTTPRequestHandler
        body = PICTURE if self.path == "/snapshot" else b"<html>a stream page</html>"
        self.send_response(200 if self.path != "/missing" else 404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        """Quiet."""


@pytest.fixture
def server_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), SnapshotServer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_a_path_is_asked_of_the_printer_itself() -> None:
    assert full_address("/webcam/?action=snapshot") == "http://127.0.0.1/webcam/?action=snapshot"
    assert full_address("http://192.0.2.10:8082/snapshot.jpg") == (
        "http://192.0.2.10:8082/snapshot.jpg"
    )


def test_only_a_jpeg_is_a_snapshot(server_url: str) -> None:
    assert snapshot_bytes(f"{server_url}/snapshot") == PICTURE
    with pytest.raises(SnapshotError, match="snapshot-not-jpeg"):
        snapshot_bytes(f"{server_url}/view")
    with pytest.raises(SnapshotError, match="snapshot-http-404"):
        snapshot_bytes(f"{server_url}/missing")


def test_moonrakers_list_gives_each_webcam_with_a_snapshot_address() -> None:
    # The Ender 2 Pro's list, 2026-12-14 (the thermal camera's address made a documentation one).
    answer = {
        "result": {
            "webcams": [
                {"name": "Main camera", "snapshot_url": "/webcam/?action=snapshot"},
                {"name": "Thermal", "snapshot_url": "http://192.0.2.180:8082/snapshot.jpg"},
                {"name": "No snapshot", "snapshot_url": ""},
                "not a webcam",
            ]
        }
    }
    assert snapshot_sources_in(answer) == [
        {"name": "Main camera", "snapshot_url": "/webcam/?action=snapshot"},
        {"name": "Thermal", "snapshot_url": "http://192.0.2.180:8082/snapshot.jpg"},
    ]
    assert snapshot_sources_in("refused") == []
