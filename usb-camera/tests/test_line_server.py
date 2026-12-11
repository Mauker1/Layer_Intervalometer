# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The socket, spoken to the way the plugin speaks to it."""

from __future__ import annotations

import shutil
import socket
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from layer_intervalometer_usb.answers import CompanionCamera, FireCamera
from layer_intervalometer_usb.line_server import CompanionAlreadyRunningError, LineServer


@pytest.fixture
def socket_path() -> Iterator[str]:
    # A Unix socket's path is limited to about a hundred bytes; pytest's own can be longer.
    directory = Path(tempfile.mkdtemp(prefix="li-usb-", dir="/tmp"))
    yield str(directory / "usb.sock")
    shutil.rmtree(directory, ignore_errors=True)


def always_ok(shot_number: int) -> str:
    return "ok"


def serving(socket_path: str, fire_camera: FireCamera = always_ok) -> LineServer:
    server = LineServer(socket_path, CompanionCamera(fire_camera, lambda: None))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def ask(socket_path: str, *request_lines: str) -> list[str]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(2)
        connection.connect(socket_path)
        reader = connection.makefile("rb")
        answers = []
        for request_line in request_lines:
            connection.sendall(request_line.encode() + b"\n")
            answers.append(reader.readline().decode().strip())
        return answers


def test_every_line_gets_one_line_back(socket_path: str) -> None:
    server = serving(socket_path)
    try:
        answers = ask(socket_path, "hello", "fire 9", "status")
    finally:
        server.shutdown()
        server.server_close()
    assert answers[0].startswith("box layer-intervalometer ")
    assert answers[1:] == ["fired 9 usb=ok", "unknown"]


def test_an_answer_that_raised_is_still_one_line(socket_path: str) -> None:
    def broken_camera(shot_number: int) -> str:
        raise RuntimeError("pretend")

    server = serving(socket_path, broken_camera)
    try:
        assert ask(socket_path, "fire 1", "hello")[0] == "error RuntimeError"
    finally:
        server.shutdown()
        server.server_close()


def test_the_socket_file_goes_when_the_server_closes(socket_path: str) -> None:
    server = serving(socket_path)
    server.shutdown()
    server.server_close()
    assert not Path(socket_path).exists()


def test_a_socket_left_behind_is_replaced(socket_path: str) -> None:
    left_behind = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    left_behind.bind(socket_path)
    left_behind.close()
    server = serving(socket_path)
    try:
        assert ask(socket_path, "fire 2") == ["fired 2 usb=ok"]
    finally:
        server.shutdown()
        server.server_close()


def test_a_second_companion_refuses_to_take_a_live_socket(socket_path: str) -> None:
    server = serving(socket_path)
    try:
        with pytest.raises(CompanionAlreadyRunningError):
            LineServer(socket_path, CompanionCamera(always_ok, lambda: None))
        assert ask(socket_path, "fire 3") == ["fired 3 usb=ok"]
    finally:
        server.shutdown()
        server.server_close()
