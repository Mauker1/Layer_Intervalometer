# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The layer intervalometer, as a Moonraker component.

Moonraker imports this file, so it runs inside Moonraker's process and on its event loop. It is
kept thin for that reason: it follows no print, decides no shot and opens no device. Every request
is passed to the layer intervalometer service on the loopback interface, and the answer is passed
back. A service that is stopped costs a client one clear error and Moonraker nothing.

What it adds is what a separate web page cannot have: a client that is already connected to
Moonraker, Fluidd and Mainsail among them, finds out that there is an intervalometer from
Moonraker's own component list, reads it behind the same login, and is told when something changed
instead of asking over and over.

It imports nothing from Moonraker, so it does not depend on where a given version keeps its names.

Only what a card needs is here: reading, a test shot, the switch that takes pictures, and the
timer. Everything else, the cameras' addresses and keys above all, stays on the plugin's own page.
"""

from __future__ import annotations

import json
from typing import Any

ENDPOINT_ROOT = "/server/layer_intervalometer"
CHANGED_EVENT = "layer_intervalometer:layer_intervalometer_changed"
DEFAULT_SERVER = "http://127.0.0.1:8096"

CONNECT_TIMEOUT_SECONDS = 2.0
READ_TIMEOUT_SECONDS = 10.0
# A test shot waits out the minimum gap first, which can be set to a minute, and then the camera.
SHOT_TIMEOUT_SECONDS = 100.0

# Said too when the service is not running. The obvious 503 is taken: Moonraker answers 503 when
# Klipper is down, and Fluidd reads it from anywhere as the printer itself having failed.
HTTP_BAD_GATEWAY = 502


class LayerIntervalometer:
    """Passes requests between Moonraker's clients and the layer intervalometer service."""

    def __init__(self, config: Any) -> None:
        self.server = config.get_server()
        self.service_url = str(config.get("server", DEFAULT_SERVER)).rstrip("/")
        self.http_client = self.server.lookup_component("http_client")
        self.server.register_notification(CHANGED_EVENT)
        for name, method, answer in (
            ("status", "GET", self._answer_status),
            ("summary", "GET", self._answer_summary),
            ("test_shot", "POST", self._fire_test_shot),
            ("take_pictures", "POST", self._switch_pictures),
            ("start_timer", "POST", self._start_timer),
            ("stop_timer", "POST", self._stop_timer),
        ):
            self.server.register_endpoint(f"{ENDPOINT_ROOT}/{name}", [method], answer)
        # The service's own way of saying that something changed. Anyone else calling it can only
        # make clients read the summary once more.
        self.server.register_endpoint(
            f"{ENDPOINT_ROOT}/changed", ["POST"], self._tell_clients, transports=["http"]
        )

    async def _answer_status(self, _web_request: Any) -> dict[str, Any]:
        """Whether the service is running. Not running is an answer here, not an error."""
        response = await self._ask("GET", "/health", None, READ_TIMEOUT_SECONDS)
        if response.has_error():
            return {"connected": False, "version": None}
        return {"connected": True, "version": response.json().get("version")}

    async def _answer_summary(self, _web_request: Any) -> Any:
        return self._answered(await self._ask("GET", "/summary", None, READ_TIMEOUT_SECONDS))

    async def _fire_test_shot(self, _web_request: Any) -> Any:
        """Fire once. A shot that was not taken is a result with its reason, not an error."""
        response = await self._ask("POST", "/test-shot", {}, SHOT_TIMEOUT_SECONDS)
        said = what_the_service_said(response)
        return said if "outcome" in said else self._answered(response)

    async def _switch_pictures(self, web_request: Any) -> dict[str, Any]:
        wanted = web_request.get_boolean("enabled")
        change = {"take_pictures": wanted}
        self._answered(await self._ask("POST", "/settings", change, READ_TIMEOUT_SECONDS))
        return {"take_pictures": wanted}

    async def _start_timer(self, _web_request: Any) -> Any:
        return self._answered(await self._ask("POST", "/timer/start", {}, READ_TIMEOUT_SECONDS))

    async def _stop_timer(self, _web_request: Any) -> Any:
        return self._answered(await self._ask("POST", "/timer/stop", {}, READ_TIMEOUT_SECONDS))

    async def _tell_clients(self, _web_request: Any) -> str:
        self.server.send_event(CHANGED_EVENT)
        return "ok"

    async def _ask(
        self, method: str, path: str, body: dict[str, Any] | None, timeout_seconds: float
    ) -> Any:
        return await self.http_client.request(
            method,
            f"{self.service_url}{path}",
            body,
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
            request_timeout=timeout_seconds,
        )

    def _answered(self, response: Any) -> Any:
        """The service's answer, or the error a client is given instead."""
        if not response.has_error():
            return response.json()
        said = what_the_service_said(response)
        reason = said.get("error") or f"The layer intervalometer did not answer: {response.error}"
        raise self.server.error(str(reason), HTTP_BAD_GATEWAY)


def what_the_service_said(response: Any) -> dict[str, Any]:
    """The service's own JSON out of a response, or nothing when it never answered.

    Read with Python's own reader. Moonraker's raises a different error where msgspec is installed.
    """
    try:
        said = json.loads(response.content)
    except ValueError:
        return {}
    return said if isinstance(said, dict) else {}


def load_component(config: Any) -> LayerIntervalometer:
    """What Moonraker calls for a `[layer_intervalometer]` section."""
    return LayerIntervalometer(config)
