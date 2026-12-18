# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The G-code scripts that arm and disarm the park macro. Plain text out, nothing sent here.

Every line is a `SET_GCODE_VARIABLE` for `LI_PARK_SHOT`, the one kind of G-code this plugin may
send (DESIGN.md 4.3). Arming sets the spot, the lift and the dwell first and the layer last:
Klipper runs a script's lines in order, between two lines of the print file, so the macro never
sees a layer armed with the previous park's spot. The speed is not set since 0.0.16: the macro's
default is the printer's own.

Since 0.1.0 an arming can also set `park_every` and `shots_taken`, for a macro that arms itself
(park 0.1.0), and the acknowledgement after each parked picture sets `shots_taken` alone.

Since 0.3.0, for a macro that declares `park_for_builtin` (park 0.3.0), a print with parked
pictures on also gets the spot, the lift and `park_for_builtin` at 1, the flag last, so that the
macro parks at every call for the built-in timelapse's frame; the print's end puts it back to 0.

Since 0.5.0 that script also sets `builtin_settle_ms`, the wait between the head's arrival and
the frame's request, from the page (never below 1.5 s, what the printer tests proved).

Since 0.3.3, for a macro that notes its calls (park 0.3.3), a print's start puts `called_layer`
back to -1, so a call left from the last print is never taken for one of this print.

Since 0.6.3 the page offers three choices for the built-in timelapse's frames during a print with
parked pictures on: every frame parked (the script above), only the frames on a parked picture's
layer (`park_for_builtin` stays 0; the settle alone is set, for those frames), or none, for a macro
that declares `builtin_in_place` (park 0.3.4), set to 1 for the print and back to 0 after it.

Since 0.9.0, for a macro that declares `return_to_print` (park 0.4.0), the way back after a park:
0 to leave the head at the spot for the slicer to move straight on, 1 to take it back to the print.
"""

from __future__ import annotations

from dataclasses import dataclass

from layer_intervalometer.park_macro import (
    BUILTIN_IN_PLACE,
    BUILTIN_SETTLE_MS,
    CALLED_LAYER,
    DISARMED,
    DWELL_MS,
    LIFT_MM,
    PARK_AT_LAYER,
    PARK_EVERY,
    PARK_FOR_BUILTIN,
    PARK_MACRO,
    PARK_X,
    PARK_Y,
    RETURN_TO_PRINT,
    SHOTS_TAKEN,
)


@dataclass(frozen=True)
class SelfArming:
    """For a macro that arms itself (park 0.1.0): how many layers on to park next (0: once), and
    the parks the service has taken pictures for so far, which the macro counts its lead from."""

    park_every: int
    shots_taken: int


def variable_line(variable: str, value: float) -> str:
    return f"SET_GCODE_VARIABLE MACRO={PARK_MACRO} VARIABLE={variable} VALUE={value!r}"


def arming_script(
    layer: int,
    spot: tuple[float, float],
    lift_mm: float,
    dwell_s: float,
    self_arming: SelfArming | None = None,
) -> str:
    """Park at the change after this layer: the spot, the lift, the wait, then the layer.

    `self_arming` only for a macro that declares its two variables: Klipper refuses a script
    that sets a variable the macro does not have, so an older macro is armed without them.
    """
    spot_x, spot_y = spot
    lines = [
        variable_line(PARK_X, round(spot_x, 2)),
        variable_line(PARK_Y, round(spot_y, 2)),
        variable_line(LIFT_MM, round(lift_mm, 2)),
        variable_line(DWELL_MS, round(dwell_s * 1000)),
    ]
    if self_arming is not None:
        lines.append(variable_line(SHOTS_TAKEN, self_arming.shots_taken))
        lines.append(variable_line(PARK_EVERY, self_arming.park_every))
    lines.append(variable_line(PARK_AT_LAYER, layer))
    return "\n".join(lines)


def acknowledgement_script(shots_taken: int) -> str:
    """Tell a self-arming macro the parks the service has taken pictures for, so it goes on."""
    return variable_line(SHOTS_TAKEN, shots_taken)


def disarming_script() -> str:
    return variable_line(PARK_AT_LAYER, DISARMED)


def no_calls_yet_script() -> str:
    return variable_line(CALLED_LAYER, DISARMED)


def builtin_parks_script(spot: tuple[float, float], lift_mm: float, settle_s: float) -> str:
    """Park at every call for the built-in timelapse's frame: spot, lift, settle, the flag last."""
    spot_x, spot_y = spot
    return "\n".join(
        [
            variable_line(PARK_X, round(spot_x, 2)),
            variable_line(PARK_Y, round(spot_y, 2)),
            variable_line(LIFT_MM, round(lift_mm, 2)),
            builtin_settle_script(settle_s),
            variable_line(PARK_FOR_BUILTIN, 1),
        ]
    )


def no_builtin_parks_script() -> str:
    return variable_line(PARK_FOR_BUILTIN, 0)


def builtin_settle_script(settle_s: float) -> str:
    """The wait before a built-in frame at a park, in the macro's milliseconds."""
    return variable_line(BUILTIN_SETTLE_MS, round(settle_s * 1000))


def frames_in_place_script(in_place: bool) -> str:
    """Every built-in frame where the head is (park 0.3.4), or back to frames at the parks."""
    return variable_line(BUILTIN_IN_PLACE, int(in_place))


def way_back_script(back_to_the_print: bool) -> str:
    """After a park, the head back to the print (1) or left at the spot to go straight on (0)."""
    return variable_line(RETURN_TO_PRINT, int(back_to_the_print))
