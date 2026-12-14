# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the companion answers to each line, in the box's line protocol (DESIGN.md section 5).

`hello` says it is a box with one output, `usb`; `fire <n>` fires the camera and says how it went.
Since 0.3.0 `camera` says whether a camera is open, and which: `camera present=yes model=<model>`,
the model last because it has spaces, or `camera present=no`. It fires nothing and never waits for
the camera. `picture` keeps the latest shot's whole JPEG for the page and says how it went:
`picture saved`, or `picture <reason>` (`camera_worker.py`). Since 0.4.0 `faults` and
`fault-trace` answer as box firmware 0.6.1 does, with the faults the companion got past
(`fault_log.py`). Since 0.4.2 `sends-pictures` says whether the open camera sends pictures to the
page: `sends-pictures yes`, `sends-pictures chdk-no-pictures` (`camera_worker.py`), or
`sends-pictures unknown` with no camera open. Everything else, `status` and
`forget` included, is `unknown`, as an older box answers
them, so Layer Intervalometer's page shows no radio for it. Exactly one line back for every line.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from layer_intervalometer_usb.fault_log import FaultLog
from layer_intervalometer_usb.service_identity import SERVICE_VERSION

HELLO_ANSWER = f"box layer-intervalometer {SERVICE_VERSION} board=usb-camera outputs=usb"
UNKNOWN_ANSWER = "unknown"
FIRE_REQUEST_WORDS = 2
CAMERA_REQUEST = "camera"
NO_CAMERA_ANSWER = "camera present=no"
PICTURE_REQUEST = "picture"
CARD_REQUEST = "card"
CARD_WORDS = {True: "yes", False: "no", None: "unknown"}
SENDS_PICTURES_REQUEST = "sends-pictures"
NOT_KNOWN = "unknown"
FAULTS_REQUEST = "faults"
TRACE_REQUEST = "fault-trace"

# Fires the camera for one shot number and returns the result word: `ok` or a reason.
FireCamera = Callable[[int], str]
# The open camera's model, or None when there is none. Answers at once.
CameraModel = Callable[[], str | None]
# Whether the open camera has a card, or None when there is no camera. Answers at once.
CameraCard = Callable[[], bool | None]
# Keeps the latest shot's whole JPEG for the page and returns the result word.
FetchPicture = Callable[[], str]
# Whether the open camera sends pictures to the page, `yes` or why not; None with no camera.
CameraPictures = Callable[[], str | None]


def no_pictures() -> str:
    return "unknown"


@dataclass(frozen=True)
class CompanionCamera:
    """What the requests ask of the camera: a shot, its model, its whole picture, its card, and
    whether it sends pictures at all."""

    fire: FireCamera
    model: CameraModel
    fetch_picture: FetchPicture = no_pictures
    card: CameraCard | None = None
    pictures: CameraPictures | None = None


def answer_to(request_line: str, camera: CompanionCamera, faults: FaultLog | None = None) -> str:
    """The one line that answers `request_line`."""
    words = request_line.split()
    one_word_answers: dict[str, Callable[[], str]] = {
        "hello": lambda: HELLO_ANSWER,
        CAMERA_REQUEST: lambda: camera_answer(camera.model()),
        PICTURE_REQUEST: lambda: f"picture {camera.fetch_picture()}",
    }
    if camera.card is not None:
        card_of = camera.card
        one_word_answers[CARD_REQUEST] = lambda: card_answer(card_of())
    if camera.pictures is not None:
        pictures_of = camera.pictures
        one_word_answers[SENDS_PICTURES_REQUEST] = lambda: sends_pictures_answer(pictures_of())
    if faults is not None:
        one_word_answers[FAULTS_REQUEST] = faults.faults_answer
        one_word_answers[TRACE_REQUEST] = faults.trace_answer
    if len(words) == 1 and words[0] in one_word_answers:
        return one_word_answers[words[0]]()
    shot_number = shot_number_in(words)
    if shot_number is None:
        return UNKNOWN_ANSWER
    return f"fired {shot_number} usb={camera.fire(shot_number)}"


def shot_number_in(words: list[str]) -> int | None:
    """The number of a well-formed `fire <n>`, or None for any other request."""
    if len(words) != FIRE_REQUEST_WORDS or words[0] != "fire" or not words[1].isdigit():
        return None
    return int(words[1])


def card_answer(has_card: bool | None) -> str:
    """`card yes`, `card no` (the camera keeps its pictures in its own memory), or `card unknown`
    with no camera open."""
    return f"card {CARD_WORDS[has_card]}"


def sends_pictures_answer(pictures_word: str | None) -> str:
    """`sends-pictures yes`, `sends-pictures <why not>`, or `sends-pictures unknown` with no camera
    open."""
    return f"{SENDS_PICTURES_REQUEST} {pictures_word or NOT_KNOWN}"


def camera_answer(model: str | None) -> str:
    if model is None:
        return NO_CAMERA_ANSWER
    return f"camera present=yes model={model}"
