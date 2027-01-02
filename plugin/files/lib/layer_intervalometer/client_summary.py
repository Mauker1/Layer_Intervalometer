# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a card inside another interface needs to know, and nothing else (since 0.10.0).

`/status` is the page's own: it changes with the page, and it names every serial device on the
printer. This is for clients that are not ours, through the Moonraker component
(`files/moonraker/layer_intervalometer.py`), so it is small, its names are kept, and it carries no
serial number and no camera's address.

It changes only when something a card shows has changed, because a change is what makes every
client read it again (`change_announcer.py`). So the print's layer is not in it: a client of
Moonraker has that already.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from layer_intervalometer.latest_picture import PICTURE_DIRECTORY, latest_pictures
from layer_intervalometer.route_sources import RouteSources

# The settings that say what is going to happen, by the names `/settings` has for them.
PLAN_SETTINGS = (
    "take_pictures",
    "shot_mode",
    "every_n_layers",
    "print_interval_s",
    "video_length_s",
    "video_fps",
    "park_for_shots",
    "timer_interval_s",
)
# What one print's row in the shot record gives.
PRINT_FIELDS = (
    "filename",
    "started_at",
    "ended",
    "asked",
    "confirmed",
    "missed",
    "pictures_off",
    "last_shot",
)
RUN_FIELDS = ("started_at", "stops_at", "ended", "asked", "confirmed", "missed")

# Under the plugin's own web address, which is guarded by the printer's login.
WEBCAM_PICTURE_PATH = "webcam/latest.jpg"
USB_CAMERA_PICTURE_PATH = "latest-picture/thumbnail.jpg"


def client_summary(
    sources: RouteSources, picture_directory: Path = Path(PICTURE_DIRECTORY)
) -> dict[str, Any]:
    """The camera, the plan, the newest print's shots, the timer and the latest picture."""
    devices = sources.box.snapshot()
    prints = sources.prints.snapshot()
    settings = sources.settings.report()["settings"]
    return {
        "camera": camera_summary(devices.get("box") or {}),
        "plan": {name: settings.get(name) for name in PLAN_SETTINGS},
        "moonraker": prints.get("moonraker"),
        "newest_print": newest_print(prints.get("prints") or []),
        "parking_problem": (prints.get("parking") or {}).get("problem"),
        "timer": timer_summary(sources.timer.snapshot().get("timer") or {}),
        "latest_picture": latest_picture(
            (devices.get("webcam") or {}).get("latest"),
            latest_pictures(picture_directory).get("thumbnail")
            if devices.get("usb_camera")
            else None,
        ),
    }


def camera_summary(box: dict[str, Any]) -> dict[str, Any]:
    """What fires the camera: a box, the USB companion or a webcam, by the kind it says it is."""
    return {
        "state": box.get("state"),
        "board": box.get("board"),
        "outputs": list(box.get("outputs") or []),
    }


def newest_print(prints: list[dict[str, Any]]) -> dict[str, Any] | None:
    return picked(prints[0], PRINT_FIELDS) if prints else None


def timer_summary(timer: dict[str, Any]) -> dict[str, Any]:
    run = timer.get("run")
    return {
        "running": bool(timer.get("running")),
        "run": picked(run, RUN_FIELDS) if run else None,
    }


def latest_picture(
    of_webcam: dict[str, Any] | None, of_usb_camera: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Where the newest picture kept is served, and when it was taken. A box keeps none."""
    kept = [
        {"path": path, "taken_at": picture["at"]}
        for path, picture in (
            (WEBCAM_PICTURE_PATH, of_webcam),
            (USB_CAMERA_PICTURE_PATH, of_usb_camera),
        )
        if picture and picture.get("at")
    ]
    return max(kept, key=lambda picture: picture["taken_at"], default=None)


def picked(row: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: row.get(name) for name in names}
