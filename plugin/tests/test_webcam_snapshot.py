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
    fresh_snapshot_bytes,
    full_address,
    snapshot_bytes,
    snapshot_sources_in,
)

PICTURE = b"\xff\xd8a snapshot\xff\xd9"
STALE_PICTURE = b"\xff\xd8the head still over the print\xff\xd9"
NOW_PICTURE = b"\xff\xd8the head parked\xff\xd9"


FIXED_ANSWERS: dict[str, tuple[int, bytes]] = {"/snapshot": (200, PICTURE), "/missing": (404, b"")}
# Addresses that answer the first ask apart, as (first answer, every later answer). The stale one is
# how Camera HW Accel's snapshot answered on The Engineer (2026-12-14): an old picture to the first
# ask after a quiet spell, the picture of the moment right after.
FIRST_ASK_ANSWERS: dict[str, tuple[tuple[int, bytes], tuple[int, bytes]]] = {
    "/stale-first": ((200, STALE_PICTURE), (200, NOW_PICTURE)),
    "/fails-first": ((503, b""), (200, PICTURE)),
}


class SnapshotHttpServer(ThreadingHTTPServer):
    """The server, with whether it has answered yet: some addresses answer the first ask apart."""

    answered_once = False


class SnapshotServer(BaseHTTPRequestHandler):
    server: SnapshotHttpServer

    def do_GET(self) -> None:  # noqa: N802  the name belongs to BaseHTTPRequestHandler
        status, body = self.answer()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def answer(self) -> tuple[int, bytes]:
        first_ask = not self.server.answered_once
        self.server.answered_once = True
        if self.path in FIRST_ASK_ANSWERS:
            first_answer, later_answer = FIRST_ASK_ANSWERS[self.path]
            return first_answer if first_ask else later_answer
        return FIXED_ANSWERS.get(self.path, (200, b"<html>a stream page</html>"))

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        """Quiet."""


@pytest.fixture
def server_url() -> Iterator[str]:
    server = SnapshotHttpServer(("127.0.0.1", 0), SnapshotServer)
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


def test_the_picture_of_the_moment_is_kept_not_the_stale_first_answer(server_url: str) -> None:
    assert fresh_snapshot_bytes(f"{server_url}/stale-first") == NOW_PICTURE


def test_a_first_answer_that_failed_does_not_cost_the_picture(server_url: str) -> None:
    assert fresh_snapshot_bytes(f"{server_url}/fails-first") == PICTURE


def test_a_second_answer_that_fails_says_why(server_url: str) -> None:
    with pytest.raises(SnapshotError, match="snapshot-http-404"):
        fresh_snapshot_bytes(f"{server_url}/missing")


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
