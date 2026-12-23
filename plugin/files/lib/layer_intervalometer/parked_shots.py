# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Parked shots: a due picture becomes a park, and the park, once the head is there, a picture.

DESIGN.md 4.10. With "Move the head out of the way" on, a layer's or a time picture that falls
due is not fired at once. The service arms the park macro for the layer the print is on; at that
layer's change the macro parks the head, waits for it to arrive and counts the park in
`shot_requests`; the next poll sees the count go up and the picture is taken while the macro
dwells. The empty bed's start frame and the frame at print end are never parked.

**A macro that arms itself** (park 0.1.0, plugin 0.1.0; DESIGN.md 4.10): for layer pictures the
service arms the macro once, with `park_every` set to the layers between pictures, and from then
on the macro sets its own next park each time it parks. The service only watches the count, takes
each picture, and acknowledges it in `shots_taken`, sent in the background so that no reading
waits on Klipper's queue. Before this, the service armed one park at a time, and on layers shorter
than its turnaround the next layer passed unarmed (21 of the Christmas tree's top layers,
2026-12-05). The macro stops arming itself when it is 3 parks ahead of the acknowledgements, and
the service disarms it when the print ends. Time pictures, and an older macro without the two
variables, are still parked one at a time.

Whenever a park cannot happen the picture is taken where the head is, at once, and the reason is
kept for the page, so parking never costs a frame:

- the macro is not on the printer, the printer's reach could not be read, the spot is out of
  reach, or Klipper refused the arming;
- the print moved past the armed layer and the count never went up: the slicer is not calling
  the macro (its Timelapse G-code line is missing);
- the macro vanished or its count went down: Klipper restarted.

A picture falling due while a park is armed is dropped: the park already coming takes it.

**The built-in timelapse's frames** (park 0.3.0, plugin 0.3.0; DESIGN.md 4.10): on a printer whose
macro declares `park_for_builtin`, the service holds that flag at 1 while a print with parked
pictures on is active, and at 0 otherwise. Held to the macro's own value at each reading, so a
flag left at 1 by a print the service did not see to its end, or a switch flipped mid-print, is put
right by the next reading. At 1 the macro parks at every call while the printer's own timelapse
records, and takes that frame parked; those parks are not counted, so no picture is fired for
them. Whether the built-in timelapse records is read here for the page only: the macro decides.

**Which built-in frames are parked** (plugin 0.6.3, park 0.3.4; his call of 2026-12-13, after a
tester saw the head park at every layer with a picture every 5 and took it for a bug): the page
chooses, and the same hold applies. Every frame (`park_for_builtin` at 1, the default, as above);
only the frames on a layer parked for a picture (`park_for_builtin` at 0: on such a layer the
head is at the spot anyway, so its frame is taken there, and the settle is sent once a print for
it); or none (`builtin_in_place` at 1, a macro from park 0.3.4 on: every frame where the head is,
before any park). An older macro asked for none gets the frames on picture layers, the nearest it
can do, and the page asks for the update.

**Armed by the macro's calls** (park 0.3.3, plugin 0.3.3; DESIGN.md 4.10): the slicers number the
macro's call differently. Snapmaker Orca calls it inside the layer change with the layer about to
start, so the call between the printer's layers k and k+1 says `LAYER=k`; mainline OrcaSlicer
calls it at the end of the layer with the layer just printed, so the same call says `LAYER=k-1`,
and it has no call before the first layer. Armed by the printer's layer number, every park in a
mainline file was dropped (`LAYER={layer_num}`) or all but the first (`{layer_num + 1}`). A
macro that notes each call's LAYER in `called_layer` is armed for the call after the latest one
instead, which is the next layer change in both; a park is given up when a later call has gone by
without it, or, with no calls at all (the slicer line missing), once the printer is two layers
past. The end frame is still armed for `{total_layer_count}`, the End G-code line's number in
both. An older macro is armed by the printer's layer number, as before.

**The way back after a park** (plugin 0.9.0, park 0.4.0; his call of 2026-12-18): while parked
pictures are on, the service holds the macro's `return_to_print` to the page's choice, straight
on (0, the default) or back to the print (1), as `park_way_back.py` decides it for the spot.
Held at each reading of a print, before any arming in the same round, as the built-in flags are,
so a Klipper restart, which puts the macro back to its default of 1, is put right by the next
reading. An older macro has no such variable and always goes back to the print; the page asks
for the update. A setting that did not go through is tried again at the next reading, and while
the macro is left going straight on when it should go back (the page's choice, or a spot near an
edge), no park is armed and a self-arming macro is stopped: the picture is taken where the head
is, and the plan card says why (a review, 2026-12-18: a Moonraker error counts as a refusal, and
the first version stopped asking for the rest of the print while the parks went on).
"""

from __future__ import annotations

import dataclasses
import logging
from collections.abc import Callable
from typing import Any

from layer_intervalometer.moonraker import MoonrakerReading
from layer_intervalometer.moonraker_script import SCRIPT_RAN, SCRIPT_REFUSED
from layer_intervalometer.park_arming import (
    SelfArming,
    acknowledgement_script,
    arming_script,
    builtin_parks_script,
    builtin_settle_script,
    disarming_script,
    frames_in_place_script,
    no_builtin_parks_script,
    no_calls_yet_script,
    way_back_script,
)
from layer_intervalometer.park_macro import DISARMED, END_LINE, ParkMacroState
from layer_intervalometer.park_way_back import way_back_for
from layer_intervalometer.printer_reach import PrinterReach, park_spot
from layer_intervalometer.setting_checks import (
    FRAMES_ALL_PARKED,
    FRAMES_IN_PLACE,
    FRAMES_ON_PICTURE_LAYERS,
)
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.shot_policy import LAST_SHOT, LAYER_SHOT, TIME_SHOT, DueShot

_log = logging.getLogger("bespok3d.layer_intervalometer")

PARKED_OCCASIONS = frozenset({LAYER_SHOT, TIME_SHOT})

NO_MACRO = "the park macro is not on the printer: install layer-intervalometer-park"
NO_REACH = "the printer's axis limits could not be read"
NOT_CALLED = (
    "the print passed the layer without parking: is LI_PARK_SHOT LAYER={layer_num} in the "
    "slicer's Timelapse G-code?"
)
MACRO_RESET = "the park macro was reset, as by a Klipper restart"
NOT_CALLED_AT_THE_END = (
    f"the print ended without parking for its last picture: is {END_LINE} at the top of the "
    "slicer's End G-code?"
)
COMPLETE = "complete"
STRAIGHT_ON_UNWANTED = (
    "the printer did not take the setting that sends the head back to the print after a park, "
    "so it is not parked until it does"
)


def no_script(script: str) -> tuple[str, str]:
    return SCRIPT_REFUSED, "no Moonraker to send it to"


def no_reach() -> PrinterReach | None:
    return None


def wants_parked_pictures(settings: IntervalometerSettings) -> bool:
    return settings.take_pictures and settings.park_for_shots


class ParkedShots:
    """The park armed now, if any, and the count of parks the macro had made when it was armed."""

    def __init__(self) -> None:
        # Both are the service's (`service_parts.py`); a test follower sends and reads nothing.
        self.run_script: Callable[[str], tuple[str, str]] = no_script
        # The acknowledgements' way out, the service's background sender (`background_scripts.py`);
        # a test follower sends them in line, through `run_script`.
        self.send_in_background: Callable[[str], None] = self.send_in_line
        self.read_reach: Callable[[], PrinterReach | None] = no_reach
        self.reach: PrinterReach | None = None
        self.armed_due: DueShot | None = None
        self.seen_requests: int | None = None
        self.macro_present = False
        self.macro_arms_itself = False
        # Armed so that the macro arms itself, layer after layer, until disarmed.
        self.arming_itself = False
        # Parks the macro made with no picture: two or more between two readings (`park-unseen`).
        self.parks_unseen = 0
        self.parks = 0
        self.problem: str | None = None
        # The print's layer count once its top layer is reached; a park there is the end frame.
        self.final_layer: int | None = None
        self.final_frame_taken = False
        # The printer's own timelapse: recording, not, or None with no such thing on the printer.
        self.builtin_timelapse: bool | None = None
        # Whether the macro takes those frames (park 0.3.0), and is set to park for them now.
        self.macro_takes_builtin_frames = False
        self.macro_parks_for_builtin = False
        # Whether the macro can take every built-in frame where the head is (park 0.3.4).
        self.macro_can_take_frames_in_place = False
        # Klipper refused to set it during this print: not asked again until the print is over.
        self.builtin_parks_refused = False
        # The settle for the frames on picture layers, sent once a print: put back between prints
        # by `keep_builtin_parks`, not by `print_started`, which comes after the first reading.
        self.builtin_settle_sent = False
        # Whether the macro can leave the head at the spot after a park (park 0.4.0), and why it
        # is held back to the print when the page asked for straight on.
        self.macro_can_go_straight_on = False
        self.way_back_held_because: str | None = None
        # The macro goes straight on when it must go back, and setting it has not gone through:
        # nothing is parked meanwhile. The warning about it is logged once a print.
        self.straight_on_unwanted = False
        self.way_back_warned = False

    @property
    def armed(self) -> bool:
        return self.armed_due is not None

    @property
    def covers_every_due_layer(self) -> bool:
        """While the macro arms itself, it parks at every due layer, seen by a reading or not."""
        return self.armed and self.arming_itself

    def send_in_line(self, script: str) -> None:
        self.run_script(script)

    def take_parks_unseen(self) -> int:
        """The parks with no picture since last asked, for the shot record; the count restarts."""
        unseen, self.parks_unseen = self.parks_unseen, 0
        return unseen

    def print_started(self, macro: ParkMacroState | None) -> None:
        """A new print: forget the last one's reach and park, and disarm a park left over."""
        self.reach = None
        self.armed_due = None
        self.arming_itself = False
        self.parks_unseen = 0
        self.problem = None
        self.final_layer = None
        self.final_frame_taken = False
        if macro is not None and macro.armed:
            self.run_script(disarming_script())
        if macro is not None and macro.notes_its_calls:
            self.run_script(no_calls_yet_script())

    def print_ended(self) -> None:
        """A park still armed will not come. The end frame's says which slicer line is missing.

        A macro that arms itself is disarmed now, so that it parks nothing in the next print the
        service is not there to follow.
        """
        armed = self.armed_due
        self.armed_due = None
        if self.arming_itself:
            self.arming_itself = False
            self.run_script(disarming_script())
        if armed is not None and self.is_final(armed.layer):
            self.unparked(armed, NOT_CALLED_AT_THE_END)

    def is_final(self, layer: int | None) -> bool:
        return self.final_layer is not None and layer is not None and layer >= self.final_layer

    def arm_final(
        self, total_layers: int, macro: ParkMacroState | None, settings: IntervalometerSettings
    ) -> None:
        """On the top layer: park for the End G-code's call, unless a park is armed already.

        A park armed now (the top layer's own, by every layer) becomes the end frame when the
        End G-code calls it, since its layer is the count. Refused, the end frame is taken at the
        print's end where the head is, as without parking.
        """
        self.final_layer = total_layers
        if self.armed and not self.armed_past(total_layers):
            self.lead_into_the_end(total_layers, macro, settings)
            return
        final = DueShot(LAST_SHOT, layer=total_layers, ending=COMPLETE)
        refusal = self.arm(final, macro, settings)
        if refusal is not None:
            self.unparked(final, refusal)

    def lead_into_the_end(
        self, total_layers: int, macro: ParkMacroState | None, settings: IntervalometerSettings
    ) -> None:
        """A park armed for a call before the End G-code's: let it arm the end frame after it.

        Only in a file like mainline OrcaSlicer's (park 0.3.3, a macro that notes its calls): the
        top layer is reached before its own call, which comes right before the End G-code's, a
        few lines apart. Left to arm itself N layers on, the macro would step over the End
        G-code's call; armed now with a step of 1, it parks the top layer's call and then the
        End G-code's. Refused, the end frame is taken at the print's end, as without parking.
        """
        armed = self.armed_due
        leads = macro is not None and macro.notes_its_calls and macro.arms_itself
        if armed is None or macro is None or not leads or self.straight_on_unwanted:
            return
        armed_layer = armed.layer or 0
        if armed_layer >= total_layers or self_armed_into(armed_layer, macro, total_layers):
            return
        spot = self.spot_for(settings)
        if isinstance(spot, str):
            return
        script = arming_script(
            armed_layer,
            spot,
            settings.park_lift_mm,
            settings.park_dwell_s,
            SelfArming(1, macro.shot_requests),
        )
        outcome, detail = self.run_script(script)
        if outcome == SCRIPT_REFUSED:
            _log.warning("the printer refused to lead the last park into the end frame: %s", detail)
            return
        self.arming_itself = True

    def armed_past(self, layer: int) -> bool:
        """A self-arming macro set for a layer past this one: every N layers can step over the
        End G-code's call, so on the top layer the end frame's own park takes its place."""
        armed = self.armed_due
        return self.arming_itself and armed is not None and (armed.layer or 0) > layer

    def unparked(self, due: DueShot, reason: str) -> DueShot:
        _log.warning("%s taken without parking: %s", due.occasion, reason)
        self.problem = reason
        return due

    def route(
        self, due: DueShot, macro: ParkMacroState | None, settings: IntervalometerSettings
    ) -> DueShot | None:
        """The shot to take now, or None when a park was armed for it (or is already coming)."""
        if not settings.park_for_shots or due.occasion not in PARKED_OCCASIONS:
            return due
        if self.armed:
            return None
        refusal = self.arm(due, macro, settings)
        return None if refusal is None else self.unparked(due, refusal)

    def arm(
        self, due: DueShot, macro: ParkMacroState | None, settings: IntervalometerSettings
    ) -> str | None:
        """Arm the macro for the layer the print is on. The reason, when it cannot be armed."""
        not_now = self.why_not_now(macro)
        if not_now is not None or macro is None:
            return not_now
        spot = self.spot_for(settings)
        if isinstance(spot, str):
            return spot
        layer = macro_layer_for(due, macro)
        self_arming = self_arming_for(due, macro, settings)
        script = arming_script(
            layer, spot, settings.park_lift_mm, settings.park_dwell_s, self_arming
        )
        outcome, detail = self.run_script(script)
        if outcome == SCRIPT_REFUSED:
            return f"the printer refused to arm the park: {detail}"
        self.armed_due = dataclasses.replace(due, layer=layer)
        self.arming_itself = self_arming is not None and self_arming.park_every > 0
        self.seen_requests = macro.shot_requests
        return None

    def why_not_now(self, macro: ParkMacroState | None) -> str | None:
        """Why no park can be armed whatever the spot: no macro, or one going the wrong way."""
        if macro is None:
            return NO_MACRO
        if self.straight_on_unwanted:
            return STRAIGHT_ON_UNWANTED
        return None

    def spot_for(self, settings: IntervalometerSettings) -> tuple[float, float] | str:
        """The park spot, reading the printer's reach once per print."""
        if self.reach is None:
            self.reach = self.read_reach()
        if self.reach is None:
            return NO_REACH
        return park_spot(settings.park_x, settings.park_y, self.reach)

    def round(
        self, reading: MoonrakerReading, settings: IntervalometerSettings
    ) -> list[DueShot]:
        """The picture a reading calls for: the head has parked, or the park will not come."""
        macro = reading.park_macro
        if reading.status is not None:
            # Without a status the printer could not be asked, which says nothing of the macro.
            self.macro_present = macro is not None
            self.macro_arms_itself = macro is not None and macro.arms_itself
            self.builtin_timelapse = reading.builtin_timelapse
            self.macro_takes_builtin_frames = macro is not None and macro.takes_builtin_frames
            self.macro_parks_for_builtin = macro is not None and macro.parks_for_builtin
            self.macro_can_take_frames_in_place = (
                macro is not None and macro.can_take_frames_in_place
            )
            self.keep_way_back(reading, settings)
            self.keep_builtin_parks(reading, settings)
        armed = self.armed_due
        if reading.status is None or armed is None:
            return []
        if self.arming_itself and not wants_parked_pictures(settings):
            self.stop_arming_itself()
            return []
        outcome = self.park_outcome(armed, macro, reading.status.current_layer)
        return [] if outcome is None else [outcome]

    def keep_builtin_parks(
        self, reading: MoonrakerReading, settings: IntervalometerSettings
    ) -> None:
        """Hold the macro to the page's choice for the built-in frames during a parked print."""
        macro = reading.park_macro
        status = reading.status
        if status is None or macro is None or not macro.takes_builtin_frames:
            return
        if not status.active:
            # Between prints: the next print may ask again after a refusal.
            self.builtin_parks_refused = False
            self.builtin_settle_sent = False
        parked_print = status.active and wants_parked_pictures(settings)
        choice = builtin_choice_for(settings, macro) if parked_print else None
        every_frame_parked = choice == FRAMES_ALL_PARKED and not self.straight_on_unwanted
        self.hold_builtin_parks(macro, every_frame_parked, settings)
        self.hold_frames_in_place(macro, choice == FRAMES_IN_PLACE)
        if choice == FRAMES_ON_PICTURE_LAYERS:
            self.send_builtin_settle(settings)

    def keep_way_back(self, reading: MoonrakerReading, settings: IntervalometerSettings) -> None:
        """Hold the macro to the page's way back after a park while parked pictures are on."""
        macro = reading.park_macro
        status = reading.status
        self.macro_can_go_straight_on = macro is not None and macro.can_go_straight_on
        if status is None or macro is None or not macro.can_go_straight_on:
            return
        if not status.active or not wants_parked_pictures(settings):
            # The macro is left as it is: it parks nothing until armed, and a parked print's first
            # reading sets it again. What was said of the last print's spot is not kept.
            self.straight_on_unwanted = False
            self.way_back_warned = status.active and self.way_back_warned
            self.way_back_held_because = None
            return
        way_back = way_back_for(settings.park_way_back, self.spot_for(settings), self.reach)
        if not way_back.back_to_the_print and macro.spot_in_use is not None:
            # A spot changed mid-print does not reach a macro already set to park.
            way_back = way_back_for(settings.park_way_back, macro.spot_in_use, self.reach)
        self.way_back_held_because = way_back.held_back_because
        if way_back.back_to_the_print != macro.goes_straight_on:
            self.straight_on_unwanted = False
            return
        outcome, detail = self.run_script(way_back_script(way_back.back_to_the_print))
        taken = outcome == SCRIPT_RAN
        self.straight_on_unwanted = way_back.back_to_the_print and not taken
        if not taken and not self.way_back_warned:
            self.way_back_warned = True
            _log.warning("the way back after a park did not reach the printer: %s", detail)
        if self.straight_on_unwanted and self.arming_itself:
            self.stop_arming_itself()

    def hold_builtin_parks(
        self, macro: ParkMacroState, wanted: bool, settings: IntervalometerSettings
    ) -> None:
        """Hold `park_for_builtin` at 1 while every built-in frame is to be parked, else at 0."""
        if wanted == macro.parks_for_builtin:
            return
        if wanted:
            self.park_for_builtin(settings)
        else:
            self.run_script(no_builtin_parks_script())

    def hold_frames_in_place(self, macro: ParkMacroState, wanted: bool) -> None:
        """Hold `builtin_in_place` at 1 while no built-in frame is to be parked (park 0.3.4)."""
        if not macro.can_take_frames_in_place or wanted == macro.takes_frames_in_place:
            return
        if wanted and self.builtin_parks_refused:
            return
        outcome, detail = self.run_script(frames_in_place_script(wanted))
        if outcome == SCRIPT_REFUSED and wanted:
            self.builtin_parks_refused = True
            _log.warning("the printer refused to keep the built-in frames in place: %s", detail)

    def send_builtin_settle(self, settings: IntervalometerSettings) -> None:
        """The wait before a built-in frame at a picture's park, once a print."""
        if self.builtin_settle_sent:
            return
        self.builtin_settle_sent = True
        self.run_script(builtin_settle_script(settings.builtin_settle_s))

    def park_for_builtin(self, settings: IntervalometerSettings) -> None:
        """Set the macro to park for every built-in frame, at the spot the pictures park at.

        With no spot (the reach unread, or the spot out of reach) nothing is set: the layer's own
        arming says why on the page. Refused once, it is not asked again this print.
        """
        spot = None if self.builtin_parks_refused else self.spot_for(settings)
        if spot is None or isinstance(spot, str):
            return
        outcome, detail = self.run_script(
            builtin_parks_script(spot, settings.park_lift_mm, settings.builtin_settle_s)
        )
        if outcome == SCRIPT_REFUSED:
            self.builtin_parks_refused = True
            _log.warning("the printer refused to park for the built-in timelapse: %s", detail)

    def stop_arming_itself(self) -> None:
        """Pictures or parking switched off mid-print: the macro stops parking."""
        self.armed_due = None
        self.arming_itself = False
        self.run_script(disarming_script())

    def park_outcome(
        self, armed: DueShot, macro: ParkMacroState | None, current_layer: int | None
    ) -> DueShot | None:
        seen = self.seen_requests or 0
        if macro is None or macro.shot_requests < seen:
            return self.dropped_park(armed, MACRO_RESET)
        if macro.shot_requests > seen:
            return self.parked(armed, macro)
        if park_passed(armed.layer or 0, macro, current_layer):
            return self.dropped_park(armed, NOT_CALLED)
        return None

    def parked(self, armed: DueShot, macro: ParkMacroState) -> DueShot:
        new_parks = macro.shot_requests - (self.seen_requests or 0)
        self.seen_requests = macro.shot_requests
        self.parks += new_parks
        self.parks_unseen += new_parks - 1
        self.problem = None
        self.armed_due = self.still_armed(armed, macro)
        if self.arming_itself:
            self.send_in_background(acknowledgement_script(macro.shot_requests))
        if self.is_final(macro.parked_layer):
            self.final_frame_taken = True
            self.armed_due = None
            return DueShot(LAST_SHOT, layer=macro.parked_layer, ending=COMPLETE)
        return dataclasses.replace(armed, layer=macro.parked_layer)

    def still_armed(self, armed: DueShot, macro: ParkMacroState) -> DueShot | None:
        """After a park: armed for the macro's own next layer while it arms itself, else not."""
        if not self.arming_itself or macro.park_at_layer == DISARMED:
            self.arming_itself = False
            return None
        return dataclasses.replace(armed, layer=macro.park_at_layer)

    def dropped_park(self, armed: DueShot, reason: str) -> DueShot:
        self.armed_due = None
        self.arming_itself = False
        return self.unparked(armed, reason)

    def report(self) -> dict[str, Any]:
        return {
            "macro_installed": self.macro_present,
            "macro_arms_itself": self.macro_arms_itself,
            "armed_for_layer": None if self.armed_due is None else self.armed_due.layer,
            "parks": self.parks,
            "problem": self.problem,
            "can_go_straight_on": self.macro_can_go_straight_on,
            "way_back_held_because": self.way_back_held_because,
        }

    def builtin_report(self) -> dict[str, Any]:
        """The printer's own timelapse, for the page: None for `recording` on a printer without."""
        return {
            "recording": self.builtin_timelapse,
            "macro_takes_its_frames": self.macro_takes_builtin_frames,
            "parks_for_it": self.macro_parks_for_builtin,
            "can_keep_frames_in_place": self.macro_can_take_frames_in_place,
        }


def builtin_choice_for(settings: IntervalometerSettings, macro: ParkMacroState) -> str:
    """The page's choice for the built-in frames, as far as this macro can follow it: a macro
    older than park 0.3.4 cannot keep every frame in place, so it parks only on picture layers."""
    if settings.builtin_frames == FRAMES_IN_PLACE and not macro.can_take_frames_in_place:
        return FRAMES_ON_PICTURE_LAYERS
    return settings.builtin_frames


def self_armed_into(layer: int, macro: ParkMacroState, total_layers: int) -> bool:
    """Whether the macro, once parked at this layer, arms itself for a call up to the end's."""
    step = macro.park_every or 0
    return step > 0 and (layer // step + 1) * step <= total_layers


def macro_layer_for(due: DueShot, macro: ParkMacroState) -> int:
    """The LAYER the macro is armed for: the next call (park 0.3.3), else the printer's layer.

    The end frame is armed for the layer count, the End G-code line's own LAYER, in either case.
    """
    printer_layer = 0 if due.layer is None else due.layer
    if due.occasion == LAST_SHOT or not macro.notes_its_calls:
        return printer_layer
    return macro.last_call_this_print(due.layer) + 1


def park_passed(armed_layer: int, macro: ParkMacroState, current_layer: int | None) -> bool:
    """Whether the armed park will not come: the print went on and the count never went up.

    An older macro: the printer is past the armed layer. One that notes its calls: a later call
    went by, or, with the slicer line missing, the printer is two layers past (in a mainline
    OrcaSlicer file the armed call comes at the end of the printer's next layer).
    """
    if current_layer is not None and current_layer > armed_layer + 1:
        return True
    if not macro.notes_its_calls:
        return current_layer is not None and current_layer > armed_layer
    return macro.last_call_this_print(current_layer) > armed_layer


def self_arming_for(
    due: DueShot, macro: ParkMacroState, settings: IntervalometerSettings
) -> SelfArming | None:
    """How to arm a macro that can arm itself: on, every N layers, for layer pictures; off (0) for
    a time picture or the end frame. None for an older macro, which has neither variable."""
    if not macro.arms_itself:
        return None
    park_every = settings.every_n_layers if due.occasion == LAYER_SHOT else 0
    return SelfArming(park_every, macro.shot_requests)
