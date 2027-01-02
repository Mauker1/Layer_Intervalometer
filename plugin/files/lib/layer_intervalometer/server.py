# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The plugin's own web interface: its routes, and the server that holds what they use.

How a request reaches a route, and how answers are sent, is `request_handling.py`.

Five paths only read: the page, the health check, `/status` (what the box watch found, the print
being followed with its shots, and the free-running timer), `/settings`, and since 0.0.27
`/box/faults` (the faults the boxes got past, with their tracebacks). The rest act, all POSTs:
`/test-shot` asks the box to fire once, `/box/forget-phones` asks it to drop every paired phone,
`/box/faults/ask` asks it for its faults at once (since 0.0.27),
`/settings` changes the settings, and `/timer/start` and `/timer/stop` start and stop the
free-running timer. Since 0.5.0 two more read, `/latest-picture/thumbnail.jpg` and
`/latest-picture/picture.jpg`, the pictures the USB camera companion keeps for the page, and
`/latest-picture/fetch` asks it for the latest shot's whole picture, refused during a print: the
camera is held for the few seconds the file takes to come off its card (`latest_picture.py`).
Since 0.7.0 the webcam's routes, under `/webcam/` (`webcam_routes.py`). Since 0.10.0 `/summary`,
what a card inside Fluidd or Mainsail needs (`client_summary.py`). Everything but the page and the
health check is guarded by nginx, not here: the service only ever listens on loopback.
"""

from __future__ import annotations

import time
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path

from layer_intervalometer.box_finder import NO_BOX
from layer_intervalometer.box_radio import FORGOTTEN, NOT_SUPPORTED
from layer_intervalometer.box_shot import SHOT_FIRED, SHOT_NOT_ANSWERED
from layer_intervalometer.box_watch import ASKED
from layer_intervalometer.client_summary import client_summary
from layer_intervalometer.console_routes import ConsoleRoutes
from layer_intervalometer.latest_picture import (
    PICTURE_DIRECTORY,
    latest_pictures,
    picture_bytes,
)
from layer_intervalometer.output_choice import NOTHING_CHOSEN
from layer_intervalometer.page import render_status_page
from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.request_handling import Route
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.service_identity import SERVICE_NAME, SERVICE_VERSION
from layer_intervalometer.webcam_routes import WebcamRoutes

HTML_CONTENT_TYPE = "text/html; charset=utf-8"
JPEG_CONTENT_TYPE = "image/jpeg"
PICTURE_SAVED = "saved"
PRINTING = "printing"
CLEARED_AT_SETTING = "print_card_cleared_at"

# The print states in which the whole picture is not asked for: the camera is in use.
PRINT_RUNNING_STATES = ("printing", "paused")

# What a test shot's outcome is answered with. Every one carries a JSON body the page reads.
SHOT_HTTP_STATUS = {
    SHOT_FIRED: HTTPStatus.OK,
    NO_BOX: HTTPStatus.CONFLICT,
    SHOT_NOT_ANSWERED: HTTPStatus.GATEWAY_TIMEOUT,
    NOTHING_CHOSEN: HTTPStatus.CONFLICT,
}

# What "Forget paired phones" is answered with. A box on firmware older than 0.4.0 cannot.
FORGET_HTTP_STATUS = {
    FORGOTTEN: HTTPStatus.OK,
    NO_BOX: HTTPStatus.CONFLICT,
    NOT_SUPPORTED: HTTPStatus.CONFLICT,
}


class IntervalometerServer(ThreadingHTTPServer):
    """The HTTP server, holding what its routes use besides the manifest."""

    def __init__(
        self,
        bind_address: str,
        port: int,
        sources: RouteSources,
        picture_directory: Path = Path(PICTURE_DIRECTORY),
    ) -> None:
        super().__init__((bind_address, port), IntervalometerRequestHandler)
        self.sources = sources
        self.picture_directory = picture_directory


class IntervalometerRequestHandler(WebcamRoutes, ConsoleRoutes):
    """The routes, each a method, registered by exact path in the tables below; the webcam's are
    `webcam_routes.py` (0.7.0), a UniFi Protect console's and Home Assistant's
    `console_routes.py` (0.8.0)."""

    server_version = f"{SERVICE_NAME}/{SERVICE_VERSION}"
    server: IntervalometerServer

    def route_sources(self) -> RouteSources:
        return self.server.sources

    def get_routes(self) -> dict[str, Route]:
        return GET_ROUTES

    def post_routes(self) -> dict[str, Route]:
        return POST_ROUTES

    def serve_status_page(self) -> None:
        body = render_status_page(SERVICE_VERSION).encode("utf-8")
        self.respond(HTTPStatus.OK, body, HTML_CONTENT_TYPE)

    def serve_health(self) -> None:
        """The service's own liveness, and nothing about the printer.

        It is what gets asked when something is wrong, so it must not depend on anything that can
        be the thing that is wrong.
        """
        self.respond_json(
            HTTPStatus.OK,
            {"service": SERVICE_NAME, "version": SERVICE_VERSION, "status": "ok"},
        )

    def serve_status(self) -> None:
        """The box and every serial device by name and kind; the print and its shots; the timer."""
        status = {
            **self.server.sources.box.snapshot(),
            **self.server.sources.prints.snapshot(),
            **self.server.sources.timer.snapshot(),
        }
        if status.get("usb_camera"):
            status["latest_picture"] = latest_pictures(self.server.picture_directory)
        status["print_card_cleared_at"] = self.print_card_cleared_at()
        self.respond_json(HTTPStatus.OK, status)

    def serve_summary(self) -> None:
        """The little a card in another interface shows, for our Moonraker component."""
        summary = client_summary(self.server.sources, self.server.picture_directory)
        self.respond_json(HTTPStatus.OK, summary)

    def print_card_cleared_at(self) -> float:
        return float(self.server.sources.settings.report()["settings"].get(CLEARED_AT_SETTING, 0.0))

    def clear_the_print_card(self) -> None:
        """Leave a finished print and the pictures kept so far off the print card (since 0.6.1),
        as of the printer's clock now. Recent prints keeps the print."""
        self.server.sources.settings.change({CLEARED_AT_SETTING: round(time.time(), 3)})
        self.respond_json(HTTPStatus.OK, {"print_card_cleared_at": self.print_card_cleared_at()})

    def serve_settings(self) -> None:
        """The settings in force, whether they are kept in a file, and any problem keeping them."""
        self.respond_json(HTTPStatus.OK, self.server.sources.settings.report())

    def change_settings(self) -> None:
        """Apply a posted change, all of it or none of it, and answer with the settings in force."""
        try:
            self.server.sources.settings.change(self.posted)
        except BadRequestError as refused:
            self.respond_json(HTTPStatus.BAD_REQUEST, {"error": str(refused)})
            return
        self.respond_json(HTTPStatus.OK, self.server.sources.settings.report())

    def fire_test_shot(self) -> None:
        """Ask the box to fire once, as soon as the minimum gap allows, and answer with it. Since
        0.6.1 the print card is cleared first, so it shows this shot's picture alone."""
        self.server.sources.settings.change({CLEARED_AT_SETTING: round(time.time(), 3)})
        shot = self.server.sources.box.fire_test_shot()
        status = SHOT_HTTP_STATUS.get(shot["outcome"], HTTPStatus.INTERNAL_SERVER_ERROR)
        self.respond_json(status, shot)

    def forget_phones(self) -> None:
        """Ask the box to drop every paired phone, and answer with its radio as it then is."""
        forgetting = self.server.sources.box.forget_phones()
        status = FORGET_HTTP_STATUS.get(forgetting["outcome"], HTTPStatus.INTERNAL_SERVER_ERROR)
        self.respond_json(status, forgetting)

    def serve_fault_history(self) -> None:
        """The faults the boxes got past, newest first, with their tracebacks (since 0.0.27)."""
        self.respond_json(HTTPStatus.OK, self.server.sources.box.fault_history())

    def ask_faults_now(self) -> None:
        """Ask the box for its faults at once, and answer with them and the history."""
        asking = self.server.sources.box.ask_faults_now()
        status = HTTPStatus.OK if asking["outcome"] == ASKED else HTTPStatus.CONFLICT
        self.respond_json(status, asking)

    def start_timer(self) -> None:
        """Start the free-running timer, unless it runs; answer with the timer as it now is."""
        self.respond_json(HTTPStatus.OK, self.server.sources.timer.start())

    def stop_timer(self) -> None:
        self.respond_json(HTTPStatus.OK, self.server.sources.timer.stop())

    def serve_thumbnail(self) -> None:
        self.serve_picture("thumbnail")

    def serve_whole_picture(self) -> None:
        self.serve_picture("picture")

    def serve_picture(self, kind: str) -> None:
        picture = picture_bytes(self.server.picture_directory, kind)
        if picture is None:
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": f"no {kind} is kept"})
            return
        self.respond(HTTPStatus.OK, picture, JPEG_CONTENT_TYPE)

    def fetch_picture(self) -> None:
        """Ask the companion for the latest shot's whole picture, unless a print runs."""
        print_state = (self.server.sources.prints.snapshot().get("print") or {}).get("state")
        if print_state in PRINT_RUNNING_STATES:
            self.respond_json(HTTPStatus.CONFLICT, {"outcome": PRINTING})
            return
        fetching = self.server.sources.box.fetch_picture()
        saved = fetching["outcome"] == PICTURE_SAVED
        self.respond_json(HTTPStatus.OK if saved else HTTPStatus.CONFLICT, fetching)


GET_ROUTES: dict[str, Route] = {
    "/": IntervalometerRequestHandler.serve_status_page,
    "/health": IntervalometerRequestHandler.serve_health,
    "/status": IntervalometerRequestHandler.serve_status,
    "/summary": IntervalometerRequestHandler.serve_summary,
    "/settings": IntervalometerRequestHandler.serve_settings,
    "/box/faults": IntervalometerRequestHandler.serve_fault_history,
    "/latest-picture/thumbnail.jpg": IntervalometerRequestHandler.serve_thumbnail,
    "/latest-picture/picture.jpg": IntervalometerRequestHandler.serve_whole_picture,
    "/webcam/latest.jpg": IntervalometerRequestHandler.serve_webcam_latest,
    "/webcam/sources": IntervalometerRequestHandler.serve_webcam_sources,
    "/webcam/download": IntervalometerRequestHandler.serve_webcam_download,
    "/webcam/pictures": IntervalometerRequestHandler.serve_webcam_picture_names,
    "/webcam/picture": IntervalometerRequestHandler.serve_webcam_picture,
}

POST_ROUTES: dict[str, Route] = {
    "/test-shot": IntervalometerRequestHandler.fire_test_shot,
    "/print-card/clear": IntervalometerRequestHandler.clear_the_print_card,
    "/box/forget-phones": IntervalometerRequestHandler.forget_phones,
    "/box/faults/ask": IntervalometerRequestHandler.ask_faults_now,
    "/settings": IntervalometerRequestHandler.change_settings,
    "/timer/start": IntervalometerRequestHandler.start_timer,
    "/timer/stop": IntervalometerRequestHandler.stop_timer,
    "/latest-picture/fetch": IntervalometerRequestHandler.fetch_picture,
    "/webcam/delete": IntervalometerRequestHandler.delete_webcam_folder,
    "/webcam/delete-all": IntervalometerRequestHandler.delete_all_webcam_folders,
    "/webcam/protect/key": IntervalometerRequestHandler.save_protect_key,
    "/webcam/protect/key-clear": IntervalometerRequestHandler.clear_protect_key,
    "/webcam/protect/cameras": IntervalometerRequestHandler.serve_protect_cameras,
    "/webcam/home-assistant/key": IntervalometerRequestHandler.save_home_assistant_token,
    "/webcam/home-assistant/key-clear": IntervalometerRequestHandler.clear_home_assistant_token,
    "/webcam/home-assistant/cameras": IntervalometerRequestHandler.serve_home_assistant_cameras,
}


def build_server(
    bind_address: str,
    port: int,
    sources: RouteSources,
    picture_directory: Path = Path(PICTURE_DIRECTORY),
) -> IntervalometerServer:
    """Build the HTTP server without starting it, so a test can bind port 0 and ask what it got."""
    return IntervalometerServer(bind_address, port, sources, picture_directory)
