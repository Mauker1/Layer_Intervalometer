# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The settings of milestone 4, and what a change to them is allowed to be.

Your calls on 2026-11-25 (DESIGN.md 4.6 and 10):

- **Take pictures starts off**, on a fresh install and on the update from 0.0.6 alike: nothing is
  fired during a print until it is switched on. The test shot works either way.
- **A shot due inside the minimum gap waits for the gap to pass, then fires** (`shot_spacing.py`).
- **The settings are changed on the plugin's own page** and kept in a file by the service.

Your calls on 2026-11-25 for the time modes (0.0.8, DESIGN.md 4.4): **10 s by default** for both
intervals; **the free-running timer stops by itself after 8 hours** unless set otherwise (0 means
never); **two choices when a print starts while the timer runs**, both fire (the default, your
call of 2026-11-21) or the timer pauses while printing.

The outputs since 0.0.20 (his calls, 2026-12-02): every output the box has fires until one is
switched off here, and the infrared light sends every code it knows, Nikon's, Canon's, Pentax's and
Sony's in that order, until chosen otherwise. A box on firmware 0.5.0 or later follows them; an
older one fires everything it has (`output_choice.py`).

Parked shots since 0.0.14 (his calls, 2026-11-29, DESIGN.md 4.10): off by default; the spot left
to the service (the back of the bed) until X and Y are typed; a 2 mm lift and a 1.5 s wait. Since
0.9.0 the head goes straight on from the spot after a park unless set back to the print.

Two acknowledgements from the page are kept with them since 0.0.12 (his calls, 2026-11-29), so
that they hold on every device: the box port on which he said his camera took the test shot
(empty until then, and a different box asks again), and the start of the last print whose missed
shots he has seen (0 for none). Neither changes when or how a picture is taken.

Two ways in, held to two standards. A change posted from the page is checked strictly: an unknown
name or a value out of range is refused with the reason, so a mistake is seen when it is made. A
file read back at start is taken leniently: what is valid is kept, anything else falls back to its
default, because a file is also what an older or newer version wrote.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import Any

from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.setting_checks import (
    BOTH_FIRE,
    FRAMES_ALL_PARKED,
    INFRARED_CODES,
    PER_LAYER,
    SETTING_CHECKS,
    STRAIGHT_ON,
)


@dataclass(frozen=True)
class IntervalometerSettings:
    """What decides when the camera fires: during a print, and on the free-running timer."""

    take_pictures: bool = False
    shot_mode: str = PER_LAYER
    every_n_layers: int = 1
    print_interval_s: float = 10.0
    # A video of a chosen length (0.0.15): 10 s at 30 frames a second unless set otherwise.
    video_length_s: float = 10.0
    video_fps: int = 30
    minimum_gap_s: float = 2.0
    frame_at_print_end: bool = True
    # Parked shots (0.0.14, DESIGN.md 4.10): off until switched on. A negative X or Y is left to
    # the service, which picks the back of the bed (`printer_reach.py`).
    park_for_shots: bool = False
    park_x: float = -1.0
    park_y: float = -1.0
    park_lift_mm: float = 2.0
    park_dwell_s: float = 1.5
    # The wait before the printer's own timelapse frame at a park (0.5.0, his call of 2026-12-09),
    # the macro's `builtin_settle_ms`. Never below what the printer tests proved (DESIGN.md 4.10).
    builtin_settle_s: float = 1.5
    # Which of the printer's own timelapse frames are parked during a print with parked pictures
    # (0.6.3, his call of 2026-12-13): every one by default, as since 0.3.0.
    builtin_frames: str = FRAMES_ALL_PARKED
    # Where the head goes after a park (0.9.0, his call of 2026-12-18): straight on by default,
    # so that it does not cross the print on its way to a prime tower placed behind it.
    park_way_back: str = STRAIGHT_ON
    timer_interval_s: float = 10.0
    timer_stop_after_h: float = 8.0
    timer_during_a_print: str = BOTH_FIRE
    # The outputs a shot fires (0.0.20): kinds switched off, and the infrared codes in the order
    # they are sent. Tuples, so the settings stay frozen; the page reads them as lists.
    outputs_off: tuple[str, ...] = ()
    # The kinds that fire only once switched on, the servo (0.0.26): none by default.
    outputs_on: tuple[str, ...] = ()
    infrared_codes: tuple[str, ...] = INFRARED_CODES
    camera_confirmed_on_port: str = ""
    misses_acknowledged_for: float = 0.0
    # When the print card was last cleared, by its Clear button or a test shot (0.6.1), in the
    # printer's own seconds since 1970: a finished print and kept pictures from before it are left
    # off the card. Set by the service, never from a browser's clock.
    print_card_cleared_at: float = 0.0
    # Where the webcam's pictures come from when not from the webcam itself (0.7.0): a snapshot
    # address chosen or typed on the page; empty for the webcam on the printer's USB.
    webcam_snapshot_url: str = ""
    # A camera's console asked for each picture instead (0.8.0, his calls of 2026-12-15 and 17):
    # UniFi Protect or Home Assistant, its address, the camera's id (a Home Assistant camera
    # entity), and whether its own certificate is accepted (on: consoles come with one no library
    # trusts). The key or token is not a setting: it is kept apart and never shown
    # (`network_camera_key.py`).
    network_camera_kind: str = ""
    network_camera_address: str = ""
    network_camera_id: str = ""
    network_camera_own_certificate: bool = True
    # The faults each device had when the line under its name was cleared (0.7.0, his ask of
    # 2026-12-14), `<count>:<at_ms>`: the line stays away until a fault after those. The Faults
    # card keeps every fault all the same.
    box_faults_cleared: str = ""
    usb_camera_faults_cleared: str = ""

    def as_report(self) -> dict[str, Any]:
        """The settings as plain values, the lists as lists, as the page and the file read them."""
        return {
            name: list(value) if isinstance(value, tuple) else value
            for name, value in dataclasses.asdict(self).items()
        }


def changed_settings(
    current: IntervalometerSettings, posted: dict[str, Any]
) -> IntervalometerSettings:
    """The settings with a posted change applied, or BadRequestError naming what is wrong.

    Any subset of the settings may be posted; what is not posted keeps its value. The whole post is
    checked before anything changes, so a refused post changes nothing.
    """
    unknown = sorted(set(posted) - set(SETTING_CHECKS))
    if unknown:
        raise BadRequestError(f"no such setting: {', '.join(unknown)}")
    if not posted:
        raise BadRequestError("the post names no setting to change")
    checked: dict[str, Any] = {
        name: SETTING_CHECKS[name](name, value) for name, value in posted.items()
    }
    return dataclasses.replace(current, **checked)


def settings_from_saved(saved: dict[str, Any]) -> IntervalometerSettings:
    """The settings a file held: every valid value kept, every other one at its default."""
    settings = IntervalometerSettings()
    for name, check in SETTING_CHECKS.items():
        if name not in saved:
            continue
        try:
            valid: dict[str, Any] = {name: check(name, saved[name])}
        except BadRequestError:
            continue
        settings = dataclasses.replace(settings, **valid)
    return settings
