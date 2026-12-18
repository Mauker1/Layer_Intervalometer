# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What each setting may be: its range or its choices, and the check a posted value goes through.

Every check raises BadRequestError naming the setting and what it must be, which is the sentence
the page shows when a change is refused. `settings.py` applies them.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from layer_intervalometer.request_body import BadRequestError

FEWEST_LAYERS_BETWEEN_SHOTS = 1
MOST_LAYERS_BETWEEN_SHOTS = 1000
SHORTEST_MINIMUM_GAP_S = 0.0
LONGEST_MINIMUM_GAP_S = 60.0
SHORTEST_INTERVAL_S = 1.0
LONGEST_INTERVAL_S = 3600.0
LONGEST_TIMER_RUN_H = 72.0
LONGEST_PORT_NAME = 255
# A print's start as seconds since 1970, up to the year 2100: far past any real one.
LATEST_PRINT_START_S = 4102444800.0
# A park coordinate: -1 leaves it to the service; past 2000 mm is no printer's bed.
LOWEST_PARK_COORDINATE = -1.0
HIGHEST_PARK_COORDINATE = 2000.0
LONGEST_PARK_LIFT_MM = 20.0
SHORTEST_PARK_DWELL_S = 0.5
LONGEST_PARK_DWELL_S = 10.0
# The wait before the built-in timelapse's frame (0.5.0): 1.5 s is the shortest the printer tests
# proved (a U1, 2026-12-08: the frame shows the head as it was up to about a second before the
# request), and his rule is that the page never goes below it.
SHORTEST_BUILTIN_SETTLE_S = 1.5
SHORTEST_VIDEO_S = 1.0
LONGEST_VIDEO_S = 3600.0
FEWEST_FRAMES_A_SECOND = 1
MOST_FRAMES_A_SECOND = 120

PER_LAYER = "per-layer"
BY_TIME = "time"
# A video of a chosen length (0.0.15, `video_length.py`): every N layers, N from the print.
VIDEO_LENGTH = "video-length"
SHOT_MODES = (PER_LAYER, BY_TIME, VIDEO_LENGTH)
BOTH_FIRE = "both-fire"
PAUSE_TIMER = "pause-timer"
TIMER_DURING_A_PRINT = (BOTH_FIRE, PAUSE_TIMER)
# The kinds of output that can be switched off, and the infrared codes that can be chosen, in the
# order a box lists them (0.0.20, his calls of 2026-12-02; box firmware 0.5.0 follows them).
# Since 0.4.0 `usb` too: the camera on the printer's USB, fired beside a box, unless switched off.
OUTPUT_KINDS = ("bluetooth", "cable", "infrared", "usb")
# The kinds that fire only once switched on (0.0.26, his call 2026-12-03): the servo, because a box
# cannot tell whether one is plugged in, and with no mount it only adds a second to every shot. A
# setting of its own, not a default in `outputs_off`: a saved `outputs_off` from before 0.0.26
# names no servo, and would switch it on.
# Since 0.7.0 the webcam too (his call, 2026-12-14, DESIGN.md 4.11): it writes its pictures to
# the printer's disk, about 140 MB a print, so it takes them only once ticked.
OPT_IN_OUTPUT_KINDS = ("servo", "webcam")
INFRARED_CODES = ("nikon", "canon", "pentax", "sony")
SNAPSHOT_ADDRESS_STARTS = ("/", "http://", "https://")
VIDEO_STREAM_STARTS = ("rtsp://", "rtsps://")
# Where the webcam's pictures come from when a camera's console is asked (0.8.0): none, UniFi
# Protect, or Home Assistant (measured 2026-12-17, DESIGN.md 4.12).
NETWORK_CAMERA_KINDS = ("", "protect", "home_assistant")
CONSOLE_ADDRESS_STARTS = ("http://", "https://")
# A Protect camera's id, or a Home Assistant camera entity (`camera.<area>_<name>_..._channel`).
NETWORK_CAMERA_ID = re.compile(r"^[A-Za-z0-9._:-]{0,255}$")
LONGEST_SNAPSHOT_ADDRESS = 500
FAULTS_SEEN_MARK = re.compile(r"^(\d{1,9}:\d{0,12})?$")
# The printer's own timelapse during a print with parked pictures (0.6.3, his call 2026-12-13):
# every frame parked, as since 0.3.0; only the frames on a layer parked for a picture; or none,
# every frame where the head is (needs park 0.3.4). `parked_shots.py` holds the macro to it.
FRAMES_ALL_PARKED = "every-frame"
FRAMES_ON_PICTURE_LAYERS = "picture-layers"
FRAMES_IN_PLACE = "in-place"
BUILTIN_FRAME_CHOICES = (FRAMES_ALL_PARKED, FRAMES_ON_PICTURE_LAYERS, FRAMES_IN_PLACE)
# Where the head goes after a park (0.9.0, his call 2026-12-18): straight on, left at the spot for
# the slicer's next lines to move it, the default; or back to where it left the print, as before
# (the only way with a macro older than park 0.4.0). `parked_shots.py` holds the macro to it.
STRAIGHT_ON = "straight-on"
BACK_TO_THE_PRINT = "back-to-the-print"
WAYS_BACK = (STRAIGHT_ON, BACK_TO_THE_PRINT)


def switch_value(name: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise BadRequestError(f"{name} must be true or false")
    return value


def layers_value(name: str, value: object) -> int:
    # bool is an int to Python, and true must not quietly mean "every 1 layers".
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadRequestError(f"{name} must be a whole number")
    if not FEWEST_LAYERS_BETWEEN_SHOTS <= value <= MOST_LAYERS_BETWEEN_SHOTS:
        raise BadRequestError(
            f"{name} must be from {FEWEST_LAYERS_BETWEEN_SHOTS} to {MOST_LAYERS_BETWEEN_SHOTS}"
        )
    return value


def number_between(name: str, value: object, lowest: float, highest: float, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BadRequestError(f"{name} must be a number of {unit}")
    if not lowest <= value <= highest:
        raise BadRequestError(f"{name} must be from {lowest:g} to {highest:g} {unit}")
    return float(value)


def gap_value(name: str, value: object) -> float:
    return number_between(name, value, SHORTEST_MINIMUM_GAP_S, LONGEST_MINIMUM_GAP_S, "seconds")


def interval_value(name: str, value: object) -> float:
    return number_between(name, value, SHORTEST_INTERVAL_S, LONGEST_INTERVAL_S, "seconds")


def run_limit_value(name: str, value: object) -> float:
    return number_between(name, value, 0.0, LONGEST_TIMER_RUN_H, "hours")


def port_value(name: str, value: object) -> str:
    """A serial port's name as the page saw it, or empty for none. Printable text only."""
    if not isinstance(value, str):
        raise BadRequestError(f"{name} must be text")
    if len(value) > LONGEST_PORT_NAME or not value.isprintable():
        raise BadRequestError(f"{name} must be a port name of printable text")
    return value


def snapshot_address_value(name: str, value: object) -> str:
    """A snapshot address: a path on the printer's web server, a full http address, or empty for
    none (0.7.0). One line of printable text with no spaces."""
    if not isinstance(value, str):
        raise BadRequestError(f"{name} must be text")
    if value.lower().startswith(VIDEO_STREAM_STARTS):
        # 0.7.3: the address people have for a network camera is often its stream; say what to
        # give instead rather than only what the address must start with.
        raise BadRequestError(
            f"{name} is a video stream (rtsp), not a picture: give the camera's snapshot address,"
            " or one a bridge such as go2rtc gives for it"
        )
    if value and not value.startswith(SNAPSHOT_ADDRESS_STARTS):
        raise BadRequestError(f"{name} must start with /, http:// or https://")
    if len(value) > LONGEST_SNAPSHOT_ADDRESS or not value.isprintable() or " " in value:
        raise BadRequestError(f"{name} must be one address of printable text with no spaces")
    return value


def console_address_value(name: str, value: object) -> str:
    """A camera console's address, http or https, or empty while none is given (0.8.0)."""
    if not isinstance(value, str):
        raise BadRequestError(f"{name} must be text")
    if value and not value.startswith(CONSOLE_ADDRESS_STARTS):
        raise BadRequestError(f"{name} must start with https:// or http://")
    if len(value) > LONGEST_SNAPSHOT_ADDRESS or not value.isprintable() or " " in value:
        raise BadRequestError(f"{name} must be one address of printable text with no spaces")
    return value


def network_camera_id_value(name: str, value: object) -> str:
    """A camera's id as its console lists it, or empty while none is chosen (0.8.0)."""
    if not isinstance(value, str) or not NETWORK_CAMERA_ID.match(value):
        raise BadRequestError(f"{name} must be a camera's id as its console lists it")
    return value


def faults_seen_value(name: str, value: object) -> str:
    """The faults a device had when its line was cleared, `<count>:<at_ms>`, or empty (0.7.0)."""
    if not isinstance(value, str) or not FAULTS_SEEN_MARK.match(value):
        raise BadRequestError(f"{name} must be <count>:<milliseconds> or empty")
    return value


def print_start_value(name: str, value: object) -> float:
    return number_between(name, value, 0.0, LATEST_PRINT_START_S, "seconds since 1970")


def park_coordinate_value(name: str, value: object) -> float:
    return number_between(
        name, value, LOWEST_PARK_COORDINATE, HIGHEST_PARK_COORDINATE, "millimetres (-1: automatic)"
    )


def park_lift_value(name: str, value: object) -> float:
    return number_between(name, value, 0.0, LONGEST_PARK_LIFT_MM, "millimetres")


def park_dwell_value(name: str, value: object) -> float:
    return number_between(name, value, SHORTEST_PARK_DWELL_S, LONGEST_PARK_DWELL_S, "seconds")


def builtin_settle_value(name: str, value: object) -> float:
    return number_between(
        name, value, SHORTEST_BUILTIN_SETTLE_S, LONGEST_PARK_DWELL_S, "seconds"
    )


def video_length_value(name: str, value: object) -> float:
    return number_between(name, value, SHORTEST_VIDEO_S, LONGEST_VIDEO_S, "seconds")


def frame_rate_value(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadRequestError(f"{name} must be a whole number")
    if not FEWEST_FRAMES_A_SECOND <= value <= MOST_FRAMES_A_SECOND:
        lowest, highest = FEWEST_FRAMES_A_SECOND, MOST_FRAMES_A_SECOND
        raise BadRequestError(f"{name} must be from {lowest} to {highest} frames a second")
    return value


def names_from(choices: tuple[str, ...]) -> Callable[[str, object], tuple[str, ...]]:
    """A list of names, each one of the choices and none twice, kept in the order given."""

    def names_value(name: str, value: object) -> tuple[str, ...]:
        if not isinstance(value, list) or any(entry not in choices for entry in value):
            raise BadRequestError(f"{name} must be a list of {', '.join(choices)}")
        if len(set(value)) != len(value):
            raise BadRequestError(f"{name} must name each of {', '.join(choices)} once at most")
        return tuple(str(entry) for entry in value)

    return names_value


def choice_of(choices: tuple[str, ...]) -> Callable[[str, object], str]:
    def choice_value(name: str, value: object) -> str:
        if value not in choices:
            raise BadRequestError(f"{name} must be one of {', '.join(choices)}")
        return str(value)

    return choice_value


SETTING_CHECKS: dict[str, Callable[[str, object], Any]] = {
    "take_pictures": switch_value,
    "shot_mode": choice_of(SHOT_MODES),
    "every_n_layers": layers_value,
    "print_interval_s": interval_value,
    "minimum_gap_s": gap_value,
    "frame_at_print_end": switch_value,
    "video_length_s": video_length_value,
    "video_fps": frame_rate_value,
    "park_for_shots": switch_value,
    "park_x": park_coordinate_value,
    "park_y": park_coordinate_value,
    "park_lift_mm": park_lift_value,
    "park_dwell_s": park_dwell_value,
    "builtin_settle_s": builtin_settle_value,
    "builtin_frames": choice_of(BUILTIN_FRAME_CHOICES),
    "park_way_back": choice_of(WAYS_BACK),
    "timer_interval_s": interval_value,
    "timer_stop_after_h": run_limit_value,
    "timer_during_a_print": choice_of(TIMER_DURING_A_PRINT),
    "outputs_off": names_from(OUTPUT_KINDS),
    "outputs_on": names_from(OPT_IN_OUTPUT_KINDS),
    "infrared_codes": names_from(INFRARED_CODES),
    "camera_confirmed_on_port": port_value,
    "misses_acknowledged_for": print_start_value,
    "print_card_cleared_at": print_start_value,
    "webcam_snapshot_url": snapshot_address_value,
    "network_camera_kind": choice_of(NETWORK_CAMERA_KINDS),
    "network_camera_address": console_address_value,
    "network_camera_id": network_camera_id_value,
    "network_camera_own_certificate": switch_value,
    "box_faults_cleared": faults_seen_value,
    "usb_camera_faults_cleared": faults_seen_value,
}
