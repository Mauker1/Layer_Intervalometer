# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the companion answers to each line, in the box's line protocol (DESIGN.md section 5).

`hello` says it is a box with one output, `usb`; `fire <n>` fires the camera and says how it went.
Since 0.3.0 `camera` says whether a camera is open, and which: `camera present=yes model=<model>`,
the model last because it has spaces, or `camera present=no`. It fires nothing and never waits for
the camera. `picture` keeps the latest shot's whole JPEG for the page and says how it went:
`picture saved`, or `picture <reason>` (`camera_worker.py`). Since 0.4.0 `faults` and
`fault-trace` answer as box firmware 0.6.1 does, with the faults the companion got past
(`fault_log.py`). Everything else, `status` and
`forget` included, is `unknown`, as an older box answers
them, so Layer Intervalometer's page shows no radio for it. Exactly one line back for every line.
"""

from __future__ import annotations

from collections.abc import Callable

from layer_intervalometer_usb.fault_log import FaultLog
from layer_intervalometer_usb.service_identity import SERVICE_VERSION

HELLO_ANSWER = f"box layer-intervalometer {SERVICE_VERSION} board=usb-camera outputs=usb"
UNKNOWN_ANSWER = "unknown"
FIRE_REQUEST_WORDS = 2
CAMERA_REQUEST = "camera"
NO_CAMERA_ANSWER = "camera present=no"
PICTURE_REQUEST = "picture"
FAULTS_REQUEST = "faults"
TRACE_REQUEST = "fault-trace"

# Fires the camera for one shot number and returns the result word: `ok` or a reason.
FireCamera = Callable[[int], str]
# The open camera's model, or None when there is none. Answers at once.
CameraModel = Callable[[], str | None]
# Keeps the latest shot's whole JPEG for the page and returns the result word.
FetchPicture = Callable[[], str]


def no_pictures() -> str:
    return "unknown"


def answer_to(
    request_line: str,
    fire_camera: FireCamera,
    camera_model: CameraModel,
    fetch_picture: FetchPicture = no_pictures,
    faults: FaultLog | None = None,
) -> str:
    """The one line that answers `request_line`."""
    words = request_line.split()
    one_word_answers: dict[str, Callable[[], str]] = {
        "hello": lambda: HELLO_ANSWER,
        CAMERA_REQUEST: lambda: camera_answer(camera_model()),
        PICTURE_REQUEST: lambda: f"picture {fetch_picture()}",
    }
    if faults is not None:
        one_word_answers[FAULTS_REQUEST] = faults.faults_answer
        one_word_answers[TRACE_REQUEST] = faults.trace_answer
    if len(words) == 1 and words[0] in one_word_answers:
        return one_word_answers[words[0]]()
    shot_number = shot_number_in(words)
    if shot_number is None:
        return UNKNOWN_ANSWER
    return f"fired {shot_number} usb={fire_camera(shot_number)}"


def shot_number_in(words: list[str]) -> int | None:
    """The number of a well-formed `fire <n>`, or None for any other request."""
    if len(words) != FIRE_REQUEST_WORDS or words[0] != "fire" or not words[1].isdigit():
        return None
    return int(words[1])


def camera_answer(model: str | None) -> str:
    if model is None:
        return NO_CAMERA_ANSWER
    return f"camera present=yes model={model}"
