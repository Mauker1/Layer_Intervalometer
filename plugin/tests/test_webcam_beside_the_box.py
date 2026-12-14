# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam in the box watch: fired once ticked, shown as the box when alone (0.7.0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from layer_intervalometer.box_watch import BoxWatch, shown_device, webcam_device


class StandInWebcam:
    """A webcam output that can, or cannot, take a picture, and counts what it was asked."""

    def __init__(self, can_shoot: bool = True) -> None:
        self.can_shoot = can_shoot
        self.fired: list[tuple[int, str]] = []
        self.looks = 0

    def look_if_due(self) -> None:
        self.looks += 1

    def available(self) -> bool:
        return self.can_shoot

    def report(self) -> dict[str, Any]:
        webcams = [{"node": "/dev/video18", "name": "HD Pro Webcam C920"}] if self.can_shoot else []
        return {"webcams": webcams, "snapshot_url": ""}

    def fire(self, shot_number: int, occasion: str) -> tuple[dict[str, Any], list[str]]:
        self.fired.append((shot_number, occasion))
        return {"outcome": "fired", "shot": shot_number, "outputs": {"webcam": "ok"}}, ["webcam"]


def a_watch(tmp_path: Path, webcam: StandInWebcam, ticked: bool) -> BoxWatch:
    watch = BoxWatch(tmp_path / "no-by-id-here", None, str(tmp_path / "no-companion.sock"))
    watch.webcam = webcam  # type: ignore[assignment]  # the stand-in has the parts the watch uses
    watch.webcam_wanted = lambda: ticked
    watch.look_once()
    return watch


def test_a_ticked_webcam_alone_takes_the_test_shot(tmp_path: Path) -> None:
    webcam = StandInWebcam()
    watch = a_watch(tmp_path, webcam, ticked=True)
    assert webcam.looks == 1, "the webcams are looked for with the box"
    report = watch.fire_test_shot()
    assert report == {"outcome": "fired", "shot": 1, "outputs": {"webcam": "ok"}}
    assert webcam.fired == [(1, "test shot")]


def test_a_webcam_not_ticked_takes_nothing(tmp_path: Path) -> None:
    webcam = StandInWebcam()
    watch = a_watch(tmp_path, webcam, ticked=False)
    assert watch.fire_test_shot() == {"outcome": "nothing-chosen"}
    assert webcam.fired == []


def test_a_webcam_that_cannot_shoot_is_no_box(tmp_path: Path) -> None:
    watch = a_watch(tmp_path, StandInWebcam(can_shoot=False), ticked=True)
    assert watch.fire_test_shot() == {"outcome": "no-box"}
    assert watch.snapshot()["box"]["state"] == "no-box"


def test_the_webcam_is_shown_as_the_box_when_alone(tmp_path: Path) -> None:
    watch = a_watch(tmp_path, StandInWebcam(), ticked=False)
    snapshot = watch.snapshot()
    assert snapshot["box"] == {"state": "found", "board": "webcam", "outputs": ["webcam"]}
    assert snapshot["webcam"]["webcams"][0]["name"] == "HD Pro Webcam C920"


def test_a_box_or_a_found_companion_comes_before_the_webcam() -> None:
    webcam = webcam_device({"webcams": [{"node": "/dev/video18"}], "snapshot_url": ""})
    box = {"state": "found", "board": "xiao-c3-carrier"}
    companion = {"state": "found", "board": "usb-camera"}
    assert shown_device(box, companion, webcam) == box
    assert shown_device({"state": "no-box"}, companion, webcam) == companion
    assert shown_device({"state": "no-box"}, None, webcam) == webcam
    assert shown_device({"state": "no-box"}, None, None) == {"state": "no-box"}
