# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The routes for a UniFi Protect console (since 0.7.4): its key, and its cameras.

Three POSTs, each answering with whether a key is set and never with the key:

- `/webcam/protect/key`, `{"key": ...}`: saves the key (Save key on the page, after Replace).
- `/webcam/protect/key-clear`: forgets it (Clear).
- `/webcam/protect/cameras`, `{"address": ..., "own_certificate": ...}`: the console's cameras,
  asked with the saved key at the address on the page, saved or not, so the list can be read
  before the outputs are saved. A POST, so the address stays out of nginx's access log.

Under `/webcam/`, so nginx guards them as it guards the pictures, and each has an exact block of
its own as every path that acts does.
"""

from __future__ import annotations

from http import HTTPStatus

from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.request_handling import JsonRequestHandler
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.setting_checks import console_address_value, switch_value
from layer_intervalometer.webcam_snapshot import SnapshotError

NO_PROTECT = {"error": "this service keeps no camera console"}


class ProtectRoutes(JsonRequestHandler):
    """The console's key and cameras, mixed into the plugin's request handler."""

    def route_sources(self) -> RouteSources:
        raise NotImplementedError

    def save_protect_key(self) -> None:
        protect = self.route_sources().protect
        if protect is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_PROTECT)
            return
        try:
            protect.key.save(self.posted.get("key"))
        except BadRequestError as refused:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(refused)})
            return
        except OSError:
            self.respond_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "the key was not kept"})
            return
        self.respond_json(HTTPStatus.OK, {"outcome": "saved", "key_set": True})

    def clear_protect_key(self) -> None:
        protect = self.route_sources().protect
        if protect is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_PROTECT)
            return
        protect.key.clear()
        self.respond_json(HTTPStatus.OK, {"outcome": "cleared", "key_set": False})

    def serve_protect_cameras(self) -> None:
        protect = self.route_sources().protect
        if protect is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_PROTECT)
            return
        try:
            address = console_address_value("address", self.posted.get("address", ""))
            own_certificate = switch_value("own_certificate", self.posted.get("own_certificate"))
        except BadRequestError as refused:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(refused)})
            return
        try:
            cameras = protect.cameras(address, own_certificate)
        except SnapshotError as failure:
            self.respond_json(HTTPStatus.BAD_GATEWAY, {"outcome": failure.reason})
            return
        self.respond_json(HTTPStatus.OK, {"outcome": "listed", "cameras": cameras})
