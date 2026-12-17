# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The routes for Home Assistant over real HTTP (0.8.0): the token saved and cleared with no
answer carrying it, and the camera entities listed with the saved token."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator

import layer_intervalometer
import pytest
from home_assistant_stand_in import FAKE_TOKEN, PROTECT_ENTITY, home_assistant
from layer_intervalometer.home_assistant_source import HomeAssistantSource
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore
from test_protect_routes import post
from test_server import StandInBox, StandInPrints, StandInTimer


@pytest.fixture
def assistant() -> HomeAssistantSource:
    return HomeAssistantSource(NetworkCameraKey(None), lambda: None)


@pytest.fixture
def service_url(assistant: HomeAssistantSource) -> Iterator[str]:
    sources = RouteSources(
        StandInBox(),
        StandInPrints(),
        SettingsStore(None),
        StandInTimer(),
        home_assistant=assistant,
    )
    server = layer_intervalometer.build_server("127.0.0.1", 0, sources)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def test_the_token_is_saved_and_cleared_and_never_answered(
    service_url: str, assistant: HomeAssistantSource
) -> None:
    status, answer = post(service_url, "/webcam/home-assistant/key", {"key": FAKE_TOKEN})
    assert status == 200 and json.loads(answer) == {"outcome": "saved", "key_set": True}
    assert assistant.key.read() == FAKE_TOKEN
    assert FAKE_TOKEN not in answer
    status, answer = post(service_url, "/webcam/home-assistant/key-clear", {})
    assert status == 200 and json.loads(answer) == {"outcome": "cleared", "key_set": False}
    assert not assistant.key.is_set()


def test_the_camera_entities_are_listed_with_the_saved_token(
    service_url: str, assistant: HomeAssistantSource
) -> None:
    assistant.key.save(FAKE_TOKEN)
    with home_assistant() as (address, record):
        posted = {"address": address, "own_certificate": True}
        status, answer = post(service_url, "/webcam/home-assistant/cameras", posted)
    assert status == 200
    assert json.loads(answer)["cameras"][0]["id"] == PROTECT_ENTITY
    assert record.requests[0] == ("/api/states", "Bearer " + FAKE_TOKEN)
    assert FAKE_TOKEN not in answer


def test_the_protect_routes_answer_that_no_console_is_kept_here(service_url: str) -> None:
    status, answer = post(service_url, "/webcam/protect/key", {"key": FAKE_TOKEN})
    assert status == 404 and FAKE_TOKEN not in answer
