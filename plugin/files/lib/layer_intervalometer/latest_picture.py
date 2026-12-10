# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The latest picture from a camera on USB, as the page shows it (since 0.5.0).

The USB camera companion 0.3.0 keeps two pictures in a folder under /tmp (its own
`latest_picture.py`): the thumbnail of every new picture, read off the camera right after the
shot, and, when the page asks (`picture`), the latest shot's whole JPEG. A small JSON file says
which shot each came from. This side only reads that folder: `/status` carries what is there,
and two fixed paths serve the two pictures. Nothing else under the folder, nor anywhere else, is
ever served (his call, 2026-12-10; the tester's ask of 2026-12-08).

A box has no way to send a picture back: only a camera on USB has one to show.

The folder's path is the same constant in the companion, and a test holds the two together.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PICTURE_DIRECTORY = "/tmp/layer-intervalometer-usb-pictures"
ABOUT_FILE = "latest.json"
# What the page may ask for, and the file each is: nothing else is ever read.
PICTURE_FILES = {"thumbnail": "thumbnail.jpg", "picture": "picture.jpg"}
PICTURE_REPLY_TIMEOUT_S = 30.0
PICTURE_ANSWER = "picture"
# `picture`, then the result word.
PICTURE_ANSWER_WORDS = 2


def latest_pictures(directory: Path) -> dict[str, Any]:
    """Each picture kept, with its shot, its file on the card and when it was kept."""
    try:
        about = json.loads((directory / ABOUT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(about, dict):
        return {}
    return {
        kind: about[kind]
        for kind, file_name in PICTURE_FILES.items()
        if isinstance(about.get(kind), dict) and (directory / file_name).is_file()
    }


def picture_bytes(directory: Path, kind: str) -> bytes | None:
    """The thumbnail or the whole picture, or None when there is none."""
    file_name = PICTURE_FILES.get(kind)
    if file_name is None:
        return None
    try:
        return (directory / file_name).read_bytes()
    except OSError:
        return None


def picture_in(answer_line: str) -> str | None:
    """The result word of a `picture` answer, or None when the line is not one."""
    words = answer_line.split()
    if len(words) != PICTURE_ANSWER_WORDS or words[0] != PICTURE_ANSWER:
        return None
    return words[1]
