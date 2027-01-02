# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Moonraker component, against the real service on a real socket.

Only Moonraker is a stand-in: what the component asks of it is to register endpoints and one
notification, and to make a web request. A route renamed on one side alone fails here instead of
on a printer.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import layer_intervalometer
import pytest
from layer_intervalometer.change_announcer import CHANGED_PATH
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore

COMPONENT_PATH = (
    Path(__file__).resolve().parent.parent / "files" / "moonraker" / "layer_intervalometer.py"
)
NOBODY_LISTENS_HERE = "http://127.0.0.1:1"
DIRECT = build_opener(ProxyHandler({}))


def load_component_module() -> Any:
    """Load the file the way Moonraker does: by its path, and as no part of our package."""
    described = importlib.util.spec_from_file_location("li_component", COMPONENT_PATH)
    assert described is not None and described.loader is not None
    module = importlib.util.module_from_spec(described)
    described.loader.exec_module(module)
    return module


COMPONENT = load_component_module()


class MoonrakerError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass
class StandInResponse:
    content: bytes
    error: Exception | None = None

    def has_error(self) -> bool:
        return self.error is not None

    def json(self) -> Any:
        return json.loads(self.content)


class StandInHttpClient:
    async def request(
        self, method: str, url: str, body: Any = None, **timeouts: float
    ) -> StandInResponse:
        assert timeouts["request_timeout"] > 0
        return await asyncio.to_thread(self._fetch, method, url, body)

    @staticmethod
    def _fetch(method: str, url: str, body: Any) -> StandInResponse:
        sent = None if body is None else json.dumps(body).encode("utf-8")
        headers = {} if body is None else {"Content-Type": "application/json"}
        try:
            request = Request(url, data=sent, method=method, headers=headers)
            with DIRECT.open(request, timeout=5) as response:
                return StandInResponse(response.read())
        except HTTPError as refused:
            return StandInResponse(refused.read(), refused)
        except OSError as unreachable:
            return StandInResponse(b"", unreachable)


@dataclass
class StandInWebRequest:
    args: dict[str, Any] = field(default_factory=dict)

    def get_boolean(self, name: str) -> bool:
        said = str(self.args.get(name)).lower()
        if said not in ("true", "false"):
            raise MoonrakerError(f"Unable to convert argument {name}")
        return said == "true"


class StandInMoonraker:
    """The server, and the config that hands it over."""

    error = MoonrakerError

    def __init__(self, service_url: str) -> None:
        self.service_url = service_url
        self.endpoints: dict[str, Any] = {}
        self.transports: dict[str, Any] = {}
        self.notifications: list[str] = []
        self.events: list[str] = []
        COMPONENT.load_component(self)

    def get_server(self) -> StandInMoonraker:
        return self

    def get(self, _option: str, _default: str) -> str:
        return self.service_url

    def lookup_component(self, _name: str) -> StandInHttpClient:
        return StandInHttpClient()

    def register_notification(self, event: str) -> None:
        self.notifications.append(event)

    def register_endpoint(
        self, path: str, _methods: list[str], answer: Any, transports: Any = None
    ) -> None:
        self.endpoints[path] = answer
        self.transports[path] = transports

    def send_event(self, event: str) -> None:
        self.events.append(event)

    def call(self, name: str, **args: Any) -> Any:
        answer = self.endpoints[f"{COMPONENT.ENDPOINT_ROOT}/{name}"]
        return asyncio.run(answer(StandInWebRequest(args)))


class StandInParts:
    """A box whose shot can miss, no prints, and a timer that only notes what it was told."""

    def __init__(self) -> None:
        self.shot: dict[str, Any] = {"outcome": "fired", "shot": 1, "outputs": {"cable": "ok"}}
        self.timer_running = False

    def snapshot(self) -> dict[str, Any]:
        return {
            "box": {"state": "found", "board": "xiao-c3", "outputs": ["cable"]},
            "prints": [],
            "timer": self.timer_report(),
        }

    def timer_report(self) -> dict[str, Any]:
        return {"running": self.timer_running, "run": None}

    def fire_test_shot(self) -> dict[str, Any]:
        return self.shot

    def start(self) -> dict[str, Any]:
        self.timer_running = True
        return self.timer_report()

    def stop(self) -> dict[str, Any]:
        self.timer_running = False
        return self.timer_report()


@pytest.fixture(name="parts")
def fixture_parts() -> StandInParts:
    return StandInParts()


@pytest.fixture(name="settings")
def fixture_settings() -> SettingsStore:
    return SettingsStore(None)


@pytest.fixture(name="moonraker")
def fixture_moonraker(parts: StandInParts, settings: SettingsStore) -> Iterator[StandInMoonraker]:
    anything: Any = parts
    sources = RouteSources(box=anything, prints=anything, settings=settings, timer=anything)
    server = layer_intervalometer.build_server("127.0.0.1", 0, sources)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    try:
        yield StandInMoonraker(f"http://127.0.0.1:{server.server_address[1]}")
    finally:
        server.shutdown()
        server.server_close()
        serving.join(timeout=5)


def test_the_status_and_the_summary_are_answered(moonraker: StandInMoonraker) -> None:
    assert moonraker.call("status") == {
        "connected": True,
        "version": layer_intervalometer.SERVICE_VERSION,
    }
    assert moonraker.call("summary")["camera"]["outputs"] == ["cable"]


def test_pictures_can_be_switched_on_and_off(
    moonraker: StandInMoonraker, settings: SettingsStore
) -> None:
    assert moonraker.call("take_pictures", enabled=True) == {"take_pictures": True}
    assert settings.current().take_pictures is True
    # In a web address a no is the text "false", and any text at all counts as true in Python.
    moonraker.call("take_pictures", enabled="false")
    assert settings.current().take_pictures is False


def test_a_switch_without_a_yes_or_a_no_changes_nothing(
    moonraker: StandInMoonraker, settings: SettingsStore
) -> None:
    with pytest.raises(MoonrakerError):
        moonraker.call("take_pictures")
    assert settings.current().take_pictures is False


@pytest.mark.parametrize("outcome", ["fired", "no-box", "no-answer", "nothing-chosen"])
def test_a_test_shot_answers_with_what_came_of_it(
    moonraker: StandInMoonraker, parts: StandInParts, outcome: str
) -> None:
    parts.shot = {"outcome": outcome}
    assert moonraker.call("test_shot") == {"outcome": outcome}


def test_the_timer_is_started_and_stopped(moonraker: StandInMoonraker, parts: StandInParts) -> None:
    assert moonraker.call("start_timer")["running"] is True
    assert parts.timer_running is True
    assert moonraker.call("stop_timer")["running"] is False


def test_a_stopped_service_is_an_answer_for_status_and_a_clear_error_for_the_rest() -> None:
    moonraker = StandInMoonraker(NOBODY_LISTENS_HERE)
    assert moonraker.call("status") == {"connected": False, "version": None}
    for name in ("summary", "test_shot", "start_timer", "stop_timer"):
        with pytest.raises(MoonrakerError, match="did not answer") as stopped:
            moonraker.call(name)
        # Never 503, which Fluidd takes to mean that the printer has failed.
        assert stopped.value.status_code == 502


def test_clients_are_told_when_the_service_says_something_changed() -> None:
    moonraker = StandInMoonraker(NOBODY_LISTENS_HERE)
    # Where the service announces it, and not open to Moonraker's own clients on the websocket.
    assert moonraker.transports[CHANGED_PATH] == ["http"]
    moonraker.call("changed")
    assert moonraker.events == moonraker.notifications
    # Moonraker names the notification after what follows the colon.
    assert moonraker.events[0].split(":")[1] == "layer_intervalometer_changed"


def test_it_offers_only_what_a_card_needs() -> None:
    names = {path.rsplit("/", 1)[1] for path in StandInMoonraker(NOBODY_LISTENS_HERE).endpoints}
    reading, acting = {"status", "summary"}, {"test_shot", "take_pictures"}
    assert names == reading | acting | {"start_timer", "stop_timer", "changed"}
