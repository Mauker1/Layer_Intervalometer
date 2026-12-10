# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The latest picture, kept where Layer Intervalometer's page can show it (since 0.3.0).

Two things are kept, each replacing the one before (his call, 2026-12-10; the tester's ask):

- **The thumbnail of every new picture**, taken from the camera right after the shot: the small
  JPEG a camera keeps inside each file (about 160 x 120). It costs a fraction of a second and
  holds nothing up, so it is kept during a print too: enough to see the head was out of the way.
- **The whole picture, on request** (`picture`), for framing the bed before a print: the JPEG of
  the latest shot, read off the card. A camera saving RAW alone has no JPEG to show; a RAW file is
  never sent to the page.

Both go into one folder under /tmp with a small JSON file saying which shot each came from, each
file written whole beside its place and renamed into it, so the page never reads half a picture.
The folder's path is the same constant in the plugin (`latest_picture.py`), and a test holds the
two together. A file that is not a JPEG is not kept: the page shows it as an image.
"""

from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

PICTURE_DIRECTORY = "/tmp/layer-intervalometer-usb-pictures"
THUMBNAIL_FILE = "thumbnail.jpg"
PICTURE_FILE = "picture.jpg"
ABOUT_FILE = "latest.json"
JPEG_START = b"\xff\xd8"
JPEG_SUFFIXES = (".jpg", ".jpeg")
# A whole JPEG off a camera of today is a few to some 25 MB; past this it is not kept in memory.
LARGEST_PICTURE_BYTES = 40 * 1024 * 1024


def is_jpeg_name(camera_path: str) -> bool:
    return camera_path.lower().endswith(JPEG_SUFFIXES)


def is_jpeg(data: bytes) -> bool:
    return data[: len(JPEG_START)] == JPEG_START


class PictureShelf:
    """The folder the latest thumbnail and picture are kept in, and what each came from."""

    def __init__(self, directory: Path = Path(PICTURE_DIRECTORY)) -> None:
        self.directory = directory

    def keep_thumbnail(self, shot_number: int | None, camera_path: str, data: bytes) -> bool:
        return self.keep(THUMBNAIL_FILE, "thumbnail", shot_number, camera_path, data)

    def keep_picture(self, shot_number: int | None, camera_path: str, data: bytes) -> bool:
        return self.keep(PICTURE_FILE, "picture", shot_number, camera_path, data)

    def keep(
        self, file_name: str, kind: str, shot_number: int | None, camera_path: str, data: bytes
    ) -> bool:
        """Write one picture and note where it came from; False when it is not a JPEG."""
        if not is_jpeg(data):
            _log.info("shot %s: %s of %s is not a JPEG, not kept", shot_number, kind, camera_path)
            return False
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            write_whole(self.directory / file_name, data)
            about = self.about()
            about[kind] = {"shot": shot_number, "file": camera_path, "at": time.time()}
            write_whole(self.directory / ABOUT_FILE, json.dumps(about).encode("utf-8"))
        except OSError as write_error:
            _log.info("the %s of shot %s could not be kept: %s", kind, shot_number, write_error)
            return False
        return True

    def about(self) -> dict[str, Any]:
        try:
            about = json.loads((self.directory / ABOUT_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return about if isinstance(about, dict) else {}


def write_whole(target: Path, data: bytes) -> None:
    """Write beside the target, then rename onto it, so a reader sees the old file or the new."""
    partial_file = target.with_name(f".{target.name}.part")
    partial_file.write_bytes(data)
    os.replace(partial_file, target)
