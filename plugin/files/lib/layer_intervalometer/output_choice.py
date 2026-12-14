# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which outputs a shot fires: the found box's outputs, less the kinds switched off, with the
infrared codes in the order chosen (0.0.20, his calls of 2026-12-02; DESIGN.md section 5).

A box on firmware 0.5.0 or later lists each infrared code as an output of its own
(`infrared:nikon`, `infrared:canon`) and takes the list on each `fire`, in the order to fire them:
`fire 12 bluetooth,cable,infrared:canon,infrared:nikon`. The box keeps no choice of its own, so
the choice travels with every shot, and the box's button still fires everything as a test.

The order is the box's own, phone, cable, light, with the codes placed where the light's first
code stands and in the order chosen: the cable before the light, because on the D7000 the cable's
focus line brings the camera's remote mode back for the light to be heard (check 13).

A box on an older firmware, and the USB camera companion, take `fire <number>` alone and fire
everything they have: `None` here, and the page says the choice does not reach them. Since 0.4.0
the companion is fired beside a box, unless `usb` is switched off: then `[]` for it, nothing to
fire, as for a box with every output off.

Since 0.7.0 the webcam is fired beside them once ticked (`webcam` in `outputs_on`), as the servo
is: it is not a box, takes no list, and is asked of the plugin itself (`webcam_output.py`).
"""

from __future__ import annotations

from typing import Any

from layer_intervalometer.setting_checks import OPT_IN_OUTPUT_KINDS

# Answered for a shot when every output the box has is switched off: nothing is sent to it.
NOTHING_CHOSEN = "nothing-chosen"

INFRARED = "infrared"
NAME_SEPARATOR = ":"
FIRMWARE_WITH_OUTPUT_LISTS = (0, 5, 0)
COMPANION_BOARD = "usb-camera"
USB_KIND = "usb"
WEBCAM_KIND = "webcam"


def kind_of(output: str) -> str:
    return output.partition(NAME_SEPARATOR)[0]


def code_of(output: str) -> str:
    return output.partition(NAME_SEPARATOR)[2]


def is_an_infrared_code(output: str) -> bool:
    return kind_of(output) == INFRARED and bool(code_of(output))


def version_numbers(version: str) -> tuple[int, ...] | None:
    """`0.5.0` as (0, 5, 0); None for anything that is not dotted whole numbers."""
    parts = version.split(".")
    if not all(part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def takes_output_lists(box: dict[str, Any]) -> bool:
    """Whether the found box takes a list on `fire`: a box, not the companion, on 0.5.0 or later."""
    if box.get("board") == COMPANION_BOARD:
        return False
    numbers = version_numbers(str(box.get("firmware", "")))
    return numbers is not None and numbers >= FIRMWARE_WITH_OUTPUT_LISTS


def is_switched_off(kind: str, outputs_off: tuple[str, ...], outputs_on: tuple[str, ...]) -> bool:
    """Off when switched off, or when it is a kind that fires only once switched on (the servo)."""
    return kind in outputs_off or (kind in OPT_IN_OUTPUT_KINDS and kind not in outputs_on)


def outputs_to_fire(
    box_outputs: list[str],
    outputs_off: tuple[str, ...],
    infrared_codes: tuple[str, ...],
    outputs_on: tuple[str, ...] = (),
) -> list[str]:
    """The box's outputs less the kinds switched off, the chosen codes in their order where the
    box's first code stands. A code the box does not list is left out. The servo fires only when
    `outputs_on` names it (0.0.26)."""
    box_codes = [code_of(output) for output in box_outputs if is_an_infrared_code(output)]
    chosen_codes = [
        f"{INFRARED}{NAME_SEPARATOR}{code}" for code in infrared_codes if code in box_codes
    ]
    chosen: list[str] = []
    for output in box_outputs:
        if is_switched_off(kind_of(output), outputs_off, outputs_on):
            continue
        if not is_an_infrared_code(output):
            chosen.append(output)
        elif code_of(output) == box_codes[0]:
            chosen.extend(chosen_codes)
    return chosen


def chosen_for(
    box: dict[str, Any],
    outputs_off: tuple[str, ...],
    infrared_codes: tuple[str, ...],
    outputs_on: tuple[str, ...] = (),
) -> list[str] | None:
    """The list a `fire` to this box carries, or None when the box takes `fire <number>` alone.
    For the USB camera companion, `[]` when `usb` is switched off."""
    if box.get("board") == COMPANION_BOARD:
        return [] if USB_KIND in outputs_off else None
    if not takes_output_lists(box):
        return None
    box_outputs = list(box.get("outputs", []))
    return outputs_to_fire(box_outputs, outputs_off, infrared_codes, outputs_on)


def webcam_is_chosen(outputs_off: tuple[str, ...], outputs_on: tuple[str, ...]) -> bool:
    """Whether a shot takes the webcam's picture: once ticked, and not switched off since."""
    return not is_switched_off(WEBCAM_KIND, outputs_off, outputs_on)
