# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The routes for a UniFi Protect console over real HTTP (0.8.0): the key saved and cleared with
no answer carrying it, and the console's cameras listed with the saved key."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator

import layer_intervalometer
import pytest
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.protect_source import ProtectSource
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore
from protect_console_stand_in import FAKE_KEY, FULL_HD_CAMERA, protect_console
from test_server import DIRECT, StandInBox, StandInPrints, StandInTimer


@pytest.fixture
def protect() -> ProtectSource:
    return ProtectSource(NetworkCameraKey(None), lambda: None)


@pytest.fixture
def service_url(protect: ProtectSource) -> Iterator[str]:
    sources = RouteSources(
        StandInBox(), StandInPrints(), SettingsStore(None), StandInTimer(), protect=protect
    )
    server = layer_intervalometer.build_server("127.0.0.1", 0, sources)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def post(service_url: str, path: str, posted: dict[str, object]) -> tuple[int, str]:
    request = urllib.request.Request(
        f"{service_url}{path}",
        data=json.dumps(posted).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with DIRECT.open(request, timeout=5) as answer:
            return answer.status, answer.read().decode()
    except urllib.error.HTTPError as refused:
        return refused.code, refused.read().decode()


def test_the_key_is_saved_and_cleared_and_never_answered(
    service_url: str, protect: ProtectSource
) -> None:
    status, answer = post(service_url, "/webcam/protect/key", {"key": FAKE_KEY})
    assert status == 200 and json.loads(answer) == {"outcome": "saved", "key_set": True}
    assert protect.key.read() == FAKE_KEY
    assert FAKE_KEY not in answer
    status, answer = post(service_url, "/webcam/protect/key-clear", {})
    assert status == 200 and json.loads(answer) == {"outcome": "cleared", "key_set": False}
    assert not protect.key.is_set()


def test_a_key_that_is_not_one_word_is_refused(service_url: str, protect: ProtectSource) -> None:
    status, answer = post(service_url, "/webcam/protect/key", {"key": "two words"})
    assert status == 400 and "two words" not in answer
    assert not protect.key.is_set()


def test_the_cameras_are_listed_with_the_saved_key(
    service_url: str, protect: ProtectSource
) -> None:
    protect.key.save(FAKE_KEY)
    with protect_console() as (address, record):
        posted = {"address": address, "own_certificate": True}
        status, answer = post(service_url, "/webcam/protect/cameras", posted)
    assert status == 200
    assert json.loads(answer)["cameras"][0] == {"id": FULL_HD_CAMERA, "name": "Workshop"}
    assert record.requests[0][1] == FAKE_KEY
    assert FAKE_KEY not in answer


def test_the_cameras_say_why_when_there_is_no_key_or_the_address_is_wrong(
    service_url: str,
) -> None:
    posted: dict[str, object] = {"address": "http://127.0.0.1:9", "own_certificate": True}
    status, answer = post(service_url, "/webcam/protect/cameras", posted)
    assert status == 502 and json.loads(answer) == {"outcome": "protect-no-key"}
    posted = {"address": "console.example", "own_certificate": True}
    status, answer = post(service_url, "/webcam/protect/cameras", posted)
    assert status == 400 and "must start with https://" in answer
