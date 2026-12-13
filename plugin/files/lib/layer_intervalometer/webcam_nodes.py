# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcams on the printer's USB, found by their driver (since 0.7.0, DESIGN.md section 4.11).

A video node counts as a webcam only when its driver is `uvcvideo` and it is the camera's picture
node, index 0 (a UVC camera also has a metadata node, index 1). Never by number: on a Snapmaker U1
`video0` to `video17` are the printer's own camera pipeline, and a webcam plugged in takes the
next free numbers, `video18` on The Engineer; on a Raspberry Pi it was `video0`. Neither is ever
guessed. A U1 has no `/dev/v4l/by-id`, so the folder in sysfs is what is read (measured
2026-12-14, The Engineer and the Ender 2 Pro).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

VIDEO_CLASS_DIRECTORY = Path("/sys/class/video4linux")
WEBCAM_DRIVER = "uvcvideo"
PICTURE_NODE_INDEX = "0"


@dataclass(frozen=True)
class WebcamNode:
    """One webcam: its device node and the name it gives itself."""

    node: str
    name: str

    def as_report(self) -> dict[str, str]:
        return {"node": self.node, "name": self.name}


def read_word(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def driver_of(video_folder: Path) -> str:
    driver_link = video_folder / "device" / "driver"
    try:
        return os.path.basename(os.readlink(driver_link))
    except OSError:
        return ""


def is_webcam_picture_node(video_folder: Path) -> bool:
    return (
        driver_of(video_folder) == WEBCAM_DRIVER
        and read_word(video_folder / "index") == PICTURE_NODE_INDEX
    )


def node_number(video_folder: Path) -> int:
    digits = video_folder.name.removeprefix("video")
    return int(digits) if digits.isdigit() else -1


def webcam_nodes(video_class_directory: Path = VIDEO_CLASS_DIRECTORY) -> list[WebcamNode]:
    """Every webcam's picture node, lowest number first; none when sysfs cannot be read."""
    try:
        folders = sorted(video_class_directory.iterdir(), key=node_number)
    except OSError:
        return []
    return [
        WebcamNode(f"/dev/{folder.name}", read_word(folder / "name") or folder.name)
        for folder in folders
        if is_webcam_picture_node(folder)
    ]


def is_webcam(node: str, video_class_directory: Path = VIDEO_CLASS_DIRECTORY) -> bool:
    """Whether this node is a webcam's picture node: checked again right before it is opened."""
    return is_webcam_picture_node(video_class_directory / os.path.basename(node))
