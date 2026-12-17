# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The routes for a camera's console (since 0.7.4): its secret, and its cameras.

For UniFi Protect under `/webcam/protect/`, for Home Assistant under `/webcam/home-assistant/`,
three POSTs each, every one answering with whether a secret is set and never with the secret:

- `key`, `{"key": ...}`: saves Protect's API key or Home Assistant's access token (Save on the
  page, after Replace).
- `key-clear`: forgets it (Clear).
- `cameras`, `{"address": ..., "own_certificate": ...}`: the cameras, asked with the saved secret
  at the address on the page, saved or not, so the list can be read before the outputs are saved.
  A POST, so the address stays out of nginx's access log.

Under `/webcam/`, so nginx guards them as it guards the pictures, and each has an exact block of
its own as every path that acts does.
"""

from __future__ import annotations

from http import HTTPStatus

from layer_intervalometer.network_camera import ConsoleSource
from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.request_handling import JsonRequestHandler
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.setting_checks import console_address_value, switch_value
from layer_intervalometer.webcam_snapshot import SnapshotError

NO_CONSOLE = {"error": "this service keeps no camera console"}


class ConsoleRoutes(JsonRequestHandler):
    """A console's secret and cameras, mixed into the plugin's request handler."""

    def route_sources(self) -> RouteSources:
        raise NotImplementedError

    def save_protect_key(self) -> None:
        self.save_console_key(self.route_sources().protect)

    def clear_protect_key(self) -> None:
        self.clear_console_key(self.route_sources().protect)

    def serve_protect_cameras(self) -> None:
        self.serve_console_cameras(self.route_sources().protect)

    def save_home_assistant_token(self) -> None:
        self.save_console_key(self.route_sources().home_assistant)

    def clear_home_assistant_token(self) -> None:
        self.clear_console_key(self.route_sources().home_assistant)

    def serve_home_assistant_cameras(self) -> None:
        self.serve_console_cameras(self.route_sources().home_assistant)

    def save_console_key(self, console: ConsoleSource | None) -> None:
        if console is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_CONSOLE)
            return
        try:
            console.key.save(self.posted.get("key"))
        except BadRequestError as refused:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(refused)})
            return
        except OSError:
            self.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "the key was not kept"})
            return
        self.respond_json(HTTPStatus.OK, {"outcome": "saved", "key_set": True})

    def clear_console_key(self, console: ConsoleSource | None) -> None:
        if console is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_CONSOLE)
            return
        console.key.clear()
        self.respond_json(HTTPStatus.OK, {"outcome": "cleared", "key_set": False})

    def serve_console_cameras(self, console: ConsoleSource | None) -> None:
        if console is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_CONSOLE)
            return
        try:
            address = console_address_value("address", self.posted.get("address", ""))
            own_certificate = switch_value("own_certificate", self.posted.get("own_certificate"))
        except BadRequestError as refused:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(refused)})
            return
        try:
            cameras = console.cameras(address, own_certificate)
        except SnapshotError as failure:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"outcome": failure.reason})
            return
        self.respond_json(HTTPStatus.OK, {"outcome": "listed", "cameras": cameras})
