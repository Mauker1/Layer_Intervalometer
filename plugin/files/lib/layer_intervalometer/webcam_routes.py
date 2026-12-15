# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam's routes (since 0.7.0): its latest picture, the snapshot addresses Moonraker lists,
a folder of pictures as a zip, a folder's pictures one by one, and deleting a folder.

Five read: `/webcam/latest.jpg`, `/webcam/sources` (Moonraker's webcams with a snapshot address,
asked when the page's chooser opens, not every refresh), `/webcam/download?folder=<name>`, and
since 0.7.3 `/webcam/pictures?folder=<name>` (the folder's pictures by name, in the order taken)
and `/webcam/picture?folder=<name>&file=<name>` (one of them), which the page reads to hand a
folder to the video tool's tab. Two act: `/webcam/delete`, a POST naming the folder, and since 0.7.3
`/webcam/delete-all`, every folder; both refused while a print runs, since the print's own
folder is being written. A folder is only ever one of
those listed, and a picture one of its folder's (`webcam_pictures.py`).
All are guarded by nginx, as every other picture is: a picture shows the inside of a room.

The zip is written to the connection as it is made, so its length is not known before: it is
sent without one, and the connection is closed after it.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any, BinaryIO, cast
from urllib.parse import parse_qs, urlsplit

from layer_intervalometer.request_handling import JsonRequestHandler
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.webcam_pictures import WebcamPictures
from layer_intervalometer.webcam_snapshot import read_snapshot_sources

JPEG_CONTENT_TYPE = "image/jpeg"
ZIP_CONTENT_TYPE = "application/zip"
PRINT_RUNNING_STATES = ("printing", "paused")
NO_PICTURES = {"error": "the webcam keeps no pictures here"}
NO_SUCH_FOLDER = {"error": "no such folder of pictures"}


class WebcamRoutes(JsonRequestHandler):
    """The webcam's routes, mixed into the plugin's request handler."""

    def route_sources(self) -> RouteSources:
        raise NotImplementedError

    def webcam_pictures(self) -> WebcamPictures | None:
        return self.route_sources().webcam_pictures

    def serve_webcam_latest(self) -> None:
        pictures = self.webcam_pictures()
        picture = None if pictures is None else pictures.latest_bytes()
        if picture is None:
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "no webcam picture is kept yet"})
            return
        self.respond(HTTPStatus.OK, picture, JPEG_CONTENT_TYPE)

    def serve_webcam_sources(self) -> None:
        sources = read_snapshot_sources(self.route_sources().moonraker_url)
        self.respond_json(HTTPStatus.OK, {"sources": sources})

    def serve_webcam_download(self) -> None:
        folder_name = self.asked_folder()
        pictures = self.webcam_pictures()
        if pictures is None or pictures.kept_folder(folder_name) is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_SUCH_FOLDER)
            return
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ZIP_CONTENT_TYPE)
        self.send_header("Content-Disposition", f'attachment; filename="{folder_name}.zip"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        # The connection's stream, which zipfile writes to as to any file it cannot seek.
        pictures.write_zip(folder_name, cast(BinaryIO, self.wfile))

    def serve_webcam_picture_names(self) -> None:
        folder_name = self.asked_folder()
        pictures = self.webcam_pictures()
        names = None if pictures is None else pictures.picture_names(folder_name)
        if names is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_SUCH_FOLDER)
            return
        self.respond_json(HTTPStatus.OK, {"folder": folder_name, "pictures": names})

    def serve_webcam_picture(self) -> None:
        pictures = self.webcam_pictures()
        folder_name, file_name = self.asked_folder(), self.asked_value("file")
        picture = None if pictures is None else pictures.picture_bytes(folder_name, file_name)
        if picture is None:
            self.respond_json(HTTPStatus.NOT_FOUND, {"error": "no such picture"})
            return
        self.respond(HTTPStatus.OK, picture, JPEG_CONTENT_TYPE)

    def delete_webcam_folder(self) -> None:
        pictures = self.webcam_pictures()
        if pictures is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_PICTURES)
            return
        if self.print_is_running():
            self.respond_json(HTTPStatus.CONFLICT, {"outcome": "printing"})
            return
        folder_name = str(self.posted.get("folder", ""))
        if not pictures.delete(folder_name):
            self.respond_json(HTTPStatus.NOT_FOUND, NO_SUCH_FOLDER)
            return
        self.respond_json(HTTPStatus.OK, {"outcome": "deleted", "folders": pictures.folders()})

    def delete_all_webcam_folders(self) -> None:
        pictures = self.webcam_pictures()
        if pictures is None:
            self.respond_json(HTTPStatus.NOT_FOUND, NO_PICTURES)
            return
        if self.print_is_running():
            self.respond_json(HTTPStatus.CONFLICT, {"outcome": "printing"})
            return
        deleted = pictures.delete_all()
        self.respond_json(HTTPStatus.OK, {"outcome": "deleted", "deleted": deleted, "folders": []})

    def asked_folder(self) -> str:
        return self.asked_value("folder")

    def asked_value(self, name: str) -> str:
        asked: dict[str, Any] = parse_qs(urlsplit(self.path).query)
        return str((asked.get(name) or [""])[0])

    def print_is_running(self) -> bool:
        print_state = (self.route_sources().prints.snapshot().get("print") or {}).get("state")
        return print_state in PRINT_RUNNING_STATES
