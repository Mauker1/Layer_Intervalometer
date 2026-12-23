# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The park macro as the service sees it: its name, its variables, and its state in an answer.

The macro is `LI_PARK_SHOT`, shipped apart in the `layer-intervalometer-park` package (DESIGN.md
4.10) so this plugin's updates never restart Klipper. A test holds the names here to the ones the
macro's own file declares.

Klipper gives a macro's variables in lower case, under the object `gcode_macro LI_PARK_SHOT`, and
leaves an object it does not know out of a query's answer without complaint. So the same query
that reads `print_stats` reads the macro, and an answer without it means the macro is not
installed (or Klipper is not ready, which `print_stats` missing says first).
"""

from __future__ import annotations

from dataclasses import dataclass

from layer_intervalometer.print_status import whole_number

PARK_MACRO = "LI_PARK_SHOT"
PARK_MACRO_OBJECT = f"gcode_macro {PARK_MACRO}"

PARK_AT_LAYER = "park_at_layer"
PARK_X = "park_x"
PARK_Y = "park_y"
LIFT_MM = "lift_mm"
DWELL_MS = "dwell_ms"
TRAVEL_MM_S = "travel_mm_s"
SHOT_REQUESTS = "shot_requests"
PARKED_LAYER = "parked_layer"
# Since park 0.1.0: the macro arms itself for the next due layer when it parks (`park_every`
# layers on), as long as the service has acknowledged all but a few of its parks (`shots_taken`).
PARK_EVERY = "park_every"
SHOTS_TAKEN = "shots_taken"
# How many parks the macro makes without the service having acknowledged them before it stops
# arming itself: a service that stopped costs at most this many parks. Written into the macro's
# own file too; a test holds the two together.
PARKS_AHEAD_AT_MOST = 3
# Since park 0.3.0: at 1, the macro parks at every call for the frame of the printer's built-in
# timelapse (Snapmaker U1), while that timelapse records. The service sets it for a print with
# parked pictures on and puts it back to 0 when the print ends (`parked_shots.py`). The macro's
# wait for a frame alone, `builtin_dwell_ms`, is left at its default (500 ms). Its wait between
# the head's arrival and the frame's request, `builtin_settle_ms` (default 1500 ms), is set from
# the page since plugin 0.5.0, never below 1.5 s: during a print the U1's frame shows the head as
# it was up to about a second earlier (DESIGN.md 4.10, seen 2026-12-08).
PARK_FOR_BUILTIN = "park_for_builtin"
BUILTIN_DWELL_MS = "builtin_dwell_ms"
BUILTIN_SETTLE_MS = "builtin_settle_ms"
# Since park 0.3.3: the LAYER of the macro's latest call, noted at the end of every call. Slicers
# number the call differently (Snapmaker Orca with the layer about to start, mainline OrcaSlicer
# with the layer just printed), so the service arms for the call after this one rather than for
# the printer's layer number, and one slicer line works in both (DESIGN.md 4.10). The service
# puts it back to -1 when a print starts.
CALLED_LAYER = "called_layer"
# Since park 0.3.4: at 1, the built-in timelapse's frame is taken where the head is, before any
# park, even on a layer parked for a picture. The service sets it for a print with parked pictures
# on when the page's choice for the printer's own timelapse is "never park for it", and puts it
# back to 0 when the print ends (`parked_shots.py`; his call, 2026-12-13, after a tester asked why
# the head parked at every layer when he had asked for a picture every 5).
BUILTIN_IN_PLACE = "builtin_in_place"
# Since park 0.4.0: at 0, the head is left at the spot after a park, for the slicer's own
# next lines to move on from, instead of being taken back to where it left the print. The service
# holds it to the page's choice while a print with parked pictures is on (`parked_shots.py`; his
# call, 2026-12-18, after a print with a prime tower behind it, placed to catch the ooze, had the
# head cross the print on its way back to the tower). The macro's own default is 1, back.
RETURN_TO_PRINT = "return_to_print"

# The variables the service sets; the macro declares these and the two it keeps itself.
SET_BY_THE_SERVICE = (PARK_AT_LAYER, PARK_X, PARK_Y, LIFT_MM, DWELL_MS, PARK_EVERY, SHOTS_TAKEN)
# Set by the service apart from any arming, and only on a macro that declares it (park 0.3.0):
# Klipper refuses a script that sets a variable the macro does not have.
SET_FOR_THE_BUILTIN_TIMELAPSE = (PARK_FOR_BUILTIN, BUILTIN_SETTLE_MS, BUILTIN_IN_PLACE)
# The same, for the way back after a park (park 0.4.0).
SET_FOR_THE_WAY_BACK = (RETURN_TO_PRINT,)
KEPT_BY_THE_MACRO = (SHOT_REQUESTS, PARKED_LAYER, CALLED_LAYER)
# Declared by the macro and no longer set by this service: since plugin 0.0.16 and park 0.0.2 the
# park goes at the printer's own top speed, the macro's default. Kept declared so that 0.0.14
# and 0.0.15, which set it to 150, still arm on a park 0.0.2 macro. And since park 0.3.0 the wait
# at a park made for the built-in timelapse alone, never set by this service.
LEFT_AT_THE_MACROS_DEFAULT = (TRAVEL_MM_S, BUILTIN_DWELL_MS)

PARK_MACRO_QUERY = (
    f"gcode_macro%20{PARK_MACRO}="
    f"{PARK_AT_LAYER},{SHOT_REQUESTS},{PARKED_LAYER},{PARK_EVERY},{SHOTS_TAKEN},{PARK_FOR_BUILTIN},"
    f"{CALLED_LAYER},{BUILTIN_IN_PLACE},{RETURN_TO_PRINT},{PARK_X},{PARK_Y}"
)

DISARMED = -1

# The slicer's End G-code line that lets the end frame be parked (0.0.17, `parked_shots.py`).
END_LINE = f"{PARK_MACRO} LAYER={{total_layer_count}}"


@dataclass(frozen=True)
class ParkMacroState:
    """What the macro holds now: the layer it is armed for, and the parks it has made.

    `park_every` and `shots_taken` are None for a macro older than park 0.1.0, which has neither
    and parks once per arming. `park_for_builtin` is None for a macro older than park 0.3.0,
    which neither declares it nor takes the built-in timelapse's frames. `called_layer` is None
    for a macro older than park 0.3.3, which is armed by the printer's layer number.
    `builtin_in_place` is None for a macro older than park 0.3.4, which takes a built-in frame
    parked whenever it parks. `return_to_print` is None for a macro older than park 0.4.0,
    which always takes the head back to the print after a park. `spot` is None until one is set.
    """

    park_at_layer: int
    shot_requests: int
    parked_layer: int
    park_every: int | None = None
    shots_taken: int | None = None
    park_for_builtin: int | None = None
    called_layer: int | None = None
    builtin_in_place: int | None = None
    return_to_print: int | None = None
    spot: tuple[float, float] | None = None

    @property
    def armed(self) -> bool:
        return self.park_at_layer > DISARMED

    @property
    def arms_itself(self) -> bool:
        """Whether this macro can arm itself for the next due layer (park 0.1.0 and later)."""
        return self.park_every is not None and self.shots_taken is not None

    @property
    def takes_builtin_frames(self) -> bool:
        """Whether this macro can park for the built-in timelapse's frames (park 0.3.0 on)."""
        return self.park_for_builtin is not None

    @property
    def parks_for_builtin(self) -> bool:
        """Whether the macro is set to park at every call for the built-in timelapse now."""
        return bool(self.park_for_builtin)

    @property
    def can_take_frames_in_place(self) -> bool:
        """Whether this macro can keep every built-in frame where the head is (park 0.3.4 on)."""
        return self.builtin_in_place is not None

    @property
    def takes_frames_in_place(self) -> bool:
        """Whether the macro is set to take the built-in frames where the head is now."""
        return bool(self.builtin_in_place)

    @property
    def can_go_straight_on(self) -> bool:
        """Whether this macro can leave the head at the spot after a park (park 0.4.0 on)."""
        return self.return_to_print is not None

    @property
    def goes_straight_on(self) -> bool:
        """Whether the macro is set to leave the head at the spot after a park now."""
        return self.return_to_print == 0

    @property
    def spot_in_use(self) -> tuple[float, float] | None:
        """The spot the next park goes to when one is already set, whatever the page says now."""
        return self.spot if self.armed or self.parks_for_builtin else None

    @property
    def notes_its_calls(self) -> bool:
        """Whether this macro notes each call's LAYER, so it is armed by calls (park 0.3.3 on)."""
        return self.called_layer is not None

    def last_call_this_print(self, printer_layer: int | None) -> int:
        """The LAYER of the latest call of this print, or DISARMED when none counts.

        Both slicers call the macro with a LAYER no higher than the printer's layer number, so a
        higher one, or one with no layer number to hold it to, is left from an earlier print.
        """
        called = DISARMED if self.called_layer is None else self.called_layer
        if printer_layer is None or called > printer_layer:
            return DISARMED
        return called


def park_macro_in(answer: object) -> ParkMacroState | None:
    """The macro's state in Moonraker's answer, or None when the answer has no such macro."""
    if not isinstance(answer, dict):
        return None
    result = answer.get("result")
    status = result.get("status") if isinstance(result, dict) else None
    variables = status.get(PARK_MACRO_OBJECT) if isinstance(status, dict) else None
    if not isinstance(variables, dict):
        return None
    numbers = [whole_number(variables.get(name)) for name in (PARK_AT_LAYER, SHOT_REQUESTS)]
    park_at_layer, shot_requests = numbers
    if park_at_layer is None or shot_requests is None:
        return None
    parked_layer = whole_number(variables.get(PARKED_LAYER))
    return ParkMacroState(
        park_at_layer,
        shot_requests,
        DISARMED if parked_layer is None else parked_layer,
        whole_number(variables.get(PARK_EVERY)),
        whole_number(variables.get(SHOTS_TAKEN)),
        whole_number(variables.get(PARK_FOR_BUILTIN)),
        whole_number(variables.get(CALLED_LAYER)),
        whole_number(variables.get(BUILTIN_IN_PLACE)),
        whole_number(variables.get(RETURN_TO_PRINT)),
        spot_in(variables),
    )


def spot_in(variables: dict[str, object]) -> tuple[float, float] | None:
    """The spot the macro holds now, or None before any was set (its own default is -1, -1)."""
    spot_x, spot_y = variables.get(PARK_X), variables.get(PARK_Y)
    if not isinstance(spot_x, int | float) or not isinstance(spot_y, int | float):
        return None
    return (float(spot_x), float(spot_y)) if spot_x >= 0 and spot_y >= 0 else None
