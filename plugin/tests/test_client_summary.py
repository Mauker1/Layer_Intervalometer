# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What other interfaces are given, and above all what they are not."""

from __future__ import annotations

import json
from typing import Any

from layer_intervalometer.client_summary import client_summary, latest_picture
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.settings_store import SettingsStore

SERIAL_NUMBER = "usb-Espressif_USB_JTAG_serial_debug_unit_FAKE-00-SERIAL"
CAMERA_ADDRESS = "http://user:password@camera.example/snapshot.jpg"


class Reporting:
    """A part that only reports, as far as the summary can tell."""

    def __init__(self, report: dict[str, Any]) -> None:
        self.reported = report

    def snapshot(self) -> dict[str, Any]:
        return self.reported


def sources_with(**changes: dict[str, Any]) -> RouteSources:
    settings = SettingsStore(None)
    settings.change({"take_pictures": True, "webcam_snapshot_url": CAMERA_ADDRESS})
    box = {
        "box": {
            "state": "found",
            "board": "xiao-c3-carrier",
            "port": SERIAL_NUMBER,
            "outputs": ["cable", "infrared"],
        },
        "serial_devices": [{"name": SERIAL_NUMBER, "kind": "box"}],
        "webcam": {"snapshot_url": CAMERA_ADDRESS, "latest": None},
        "usb_camera": None,
    }
    prints = {"moonraker": "ok", "prints": [], "parking": {"problem": None}}
    timer = {"timer": {"running": False, "run": None}}
    parts: dict[str, Any] = {
        "box": Reporting({**box, **changes.get("box", {})}),
        "prints": Reporting({**prints, **changes.get("prints", {})}),
        "timer": Reporting({**timer, **changes.get("timer", {})}),
    }
    return RouteSources(settings=settings, **parts)


def a_print(filename: str) -> dict[str, Any]:
    return {
        "filename": filename,
        "started_at": 1_796_400_000.0,
        "ended": None,
        "asked": 3,
        "confirmed": 2,
        "missed": {"no-box": 1},
        "pictures_off": 0,
        "last_shot": {"layer": 3},
        "by_output": {"cable": {"asked": 3, "sent": 2}},
        "partly_missed": {},
    }


def test_it_says_what_fires_and_what_is_planned() -> None:
    summary = client_summary(sources_with())
    assert summary["camera"] == {
        "state": "found",
        "board": "xiao-c3-carrier",
        "outputs": ["cable", "infrared"],
    }
    assert summary["plan"]["take_pictures"] is True
    assert summary["newest_print"] is None


def test_no_serial_number_and_no_camera_address_is_given_out() -> None:
    given = json.dumps(client_summary(sources_with()))
    assert SERIAL_NUMBER not in given
    assert CAMERA_ADDRESS not in given


def test_only_the_newest_print_is_in_it() -> None:
    shown = client_summary(
        sources_with(prints={"prints": [a_print("new.gcode"), a_print("old.gcode")]})
    )["newest_print"]
    assert shown["filename"] == "new.gcode"
    assert (shown["asked"], shown["confirmed"], shown["missed"]) == (3, 2, {"no-box": 1})


def test_another_layer_is_no_change() -> None:
    # Every change makes every client read it again.
    layers = [{"print": {"state": "printing", "current_layer": layer}} for layer in (4, 5)]
    first, second = (client_summary(sources_with(prints=layer)) for layer in layers)
    assert first == second


def test_the_newer_of_the_two_pictures_is_the_latest() -> None:
    webcam, usb_camera = {"at": 20.0}, {"at": 30.0}
    assert latest_picture(webcam, usb_camera) == {
        "path": "latest-picture/thumbnail.jpg",
        "taken_at": 30.0,
    }
    assert latest_picture(webcam, None) == {"path": "webcam/latest.jpg", "taken_at": 20.0}
    assert latest_picture(None, None) is None
