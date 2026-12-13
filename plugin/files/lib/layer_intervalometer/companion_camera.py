# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the USB camera companion has a camera open, asked every few seconds (since 0.5.0).

The companion 0.3.0 answers `camera` with one line: `camera present=yes model=<model>`, the model
last because it has spaces in it, or `camera present=no` (DESIGN.md section 5). It fires nothing
and answers at once, from what its camera process last saw: a camera switched off, asleep or
unplugged has left USB, and reads as none within a few seconds.

An older companion answers `unknown`, and nothing is then said about its camera: the page keeps
its sentence that only a test shot can tell (his call, 2026-12-10: say what is known, never guess).

Since 0.6.1 a camera that is there is asked `card` too (companion 0.4.1): `card yes`, or `card no`
when its pictures land in its own memory rather than on a card, and are lost (a 1000D with its
card left in a computer, 2026-12-11). The report's `card` is then true or false; an older
companion answers `unknown`, and `card` is null: not known, never guessed.

Since 0.6.4 it is asked `sends-pictures` too (companion 0.4.2): `sends-pictures yes`, or
`sends-pictures chdk-no-pictures` for a camera on CHDK, whose pictures the camera library cannot
read after the first (DESIGN.md section 4.8). The report's `pictures` is that word; an older
companion answers `unknown`, and `pictures` is null, and the page is as it was.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

from layer_intervalometer.box_question import ask_box
from layer_intervalometer.descriptor_line import DescriptorLine

CAMERA_REQUEST = "camera"
CAMERA_ANSWER = "camera"
PRESENT_YES = "present=yes"
PRESENT_NO = "present=no"
MODEL_FIELD = " model="
CARD_REQUEST = "card"
CARD_ANSWERS = {"card yes": True, "card no": False}
SENDS_PICTURES_REQUEST = "sends-pictures"
PICTURES_WORDS = ("yes", "chdk-no-pictures")

CAMERA_REPLY_TIMEOUT_S = 2.0
# As often as the box's radio: soon enough that a camera switched on shows while someone looks.
CAMERA_INTERVAL_S = 5.0


@dataclass(frozen=True)
class CameraOnUsb:
    present: bool
    model: str
    card: bool | None = None
    pictures: str | None = None

    def as_report(self) -> dict[str, Any]:
        return {
            "present": self.present,
            "model": self.model,
            "card": self.card,
            "pictures": self.pictures,
        }


def card_in(answer_line: str) -> bool | None:
    """Whether a `card` answer says the camera has a card; None when it does not say."""
    return CARD_ANSWERS.get(answer_line.strip())


def pictures_in(answer_line: str) -> str | None:
    """`yes` or why the camera sends no pictures, from a `sends-pictures` answer; None when it
    does not say."""
    request, _, pictures_word = answer_line.strip().partition(" ")
    if request != SENDS_PICTURES_REQUEST or pictures_word not in PICTURES_WORDS:
        return None
    return pictures_word


def camera_in(answer_line: str) -> CameraOnUsb | None:
    """The camera a `camera` answer describes, or None when the line is not one."""
    line = answer_line.strip()
    if line.split() == [CAMERA_ANSWER, PRESENT_NO]:
        return CameraOnUsb(present=False, model="")
    head, separator, model = line.partition(MODEL_FIELD)
    if not separator or not model or head.split() != [CAMERA_ANSWER, PRESENT_YES]:
        return None
    return CameraOnUsb(present=True, model=model)


class CameraOnUsbWatch:
    """The companion's camera as last asked. Called with the companion's lock held."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.camera: CameraOnUsb | None = None
        self.last_look = 0.0

    def report(self) -> dict[str, Any] | None:
        with self.lock:
            return None if self.camera is None else self.camera.as_report()

    def look_if_due(self, line: DescriptorLine) -> None:
        if time.monotonic() - self.last_look < CAMERA_INTERVAL_S:
            return
        self.last_look = time.monotonic()
        camera = ask_box(line, CAMERA_REQUEST, camera_in, CAMERA_REPLY_TIMEOUT_S)
        if camera is not None and camera.present:
            card = ask_box(line, CARD_REQUEST, card_in, CAMERA_REPLY_TIMEOUT_S)
            pictures = ask_box(line, SENDS_PICTURES_REQUEST, pictures_in, CAMERA_REPLY_TIMEOUT_S)
            camera = CameraOnUsb(camera.present, camera.model, card, pictures)
        self.keep(camera)

    def clear(self) -> None:
        self.keep(None)
        self.last_look = 0.0

    def keep(self, camera: CameraOnUsb | None) -> None:
        with self.lock:
            self.camera = camera
