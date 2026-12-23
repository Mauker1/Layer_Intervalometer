# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the head goes after a park (plugin 0.9.0, park 0.4.0; his call of 2026-12-18).

A tester's print had a prime tower behind it to catch the ooze, and the head crossed the print on
its way back from the spot, then went to the tower: the drop landed on the print. Straight on, the
macro leaves the head at the spot and the slicer's own next lines take it to the tower. These
tests hold the decision (`park_way_back.py`), the macro's side, and the service holding the
macro to the page's choice during a print.
"""

from __future__ import annotations

import re

import layer_intervalometer
from layer_intervalometer.clocks import Clocks
from layer_intervalometer.moonraker import MoonrakerReading
from layer_intervalometer.moonraker_script import SCRIPT_REFUSED, SCRIPT_UNANSWERED
from layer_intervalometer.park_arming import disarming_script, way_back_script
from layer_intervalometer.park_macro import PARK_MACRO_QUERY, ParkMacroState, park_macro_in
from layer_intervalometer.park_way_back import ROOM_FOR_THE_SLICERS_LIFT_MM, way_back_for
from layer_intervalometer.parked_shots import STRAIGHT_ON_UNWANTED
from layer_intervalometer.print_follower import PrintFollower
from layer_intervalometer.print_status import PrintStatus
from layer_intervalometer.setting_checks import WAYS_BACK
from layer_intervalometer.settings import IntervalometerSettings
from test_park_macro import GCODE, GCODE_LINES, MACRO_TEXT, answer_with
from test_parked_shots import (
    PARKED,
    U1_REACH,
    ChangingSettings,
    StandInBox,
    StandInMoonraker,
    follow,
    follower_for,
)

STRAIGHT_ON = way_back_script(back_to_the_print=False)
BACK = way_back_script(back_to_the_print=True)
BACK_TO_THE_PRINT = IntervalometerSettings(
    take_pictures=True, park_for_shots=True, park_way_back="back-to-the-print"
)
# The back right corner of a U1's reach: closer to both limits than the slicer's lift needs.
CORNER = IntervalometerSettings(take_pictures=True, park_for_shots=True, park_x=268, park_y=333)


def way_backs(moonraker: StandInMoonraker) -> list[str]:
    """The way-back lines among the scripts sent: arming and the print's start send others."""
    return [script for script in moonraker.scripts if "return_to_print" in script]


def arms_itself(follower: PrintFollower) -> bool:
    """Read afresh each time: mypy would otherwise hold the first answer for the second."""
    return follower.parked.arming_itself


def macro_0_4_0(return_to_print: int) -> ParkMacroState:
    return ParkMacroState(-1, 0, -1, 0, 0, 0, -1, 0, return_to_print)


def printing_with(macro: ParkMacroState, state: str = "printing") -> MoonrakerReading:
    return MoonrakerReading(PrintStatus(state, "example-cube.gcode", 1, 6), park_macro=macro)


def idle_with(macro: ParkMacroState) -> MoonrakerReading:
    return MoonrakerReading(PrintStatus("standby", "", None, None), park_macro=macro)


# The decision.


def test_straight_on_is_followed_with_room_around_the_spot() -> None:
    assert not way_back_for("straight-on", (135.5, 267.0), U1_REACH).back_to_the_print


def test_back_to_the_print_is_followed_as_chosen() -> None:
    way_back = way_back_for("back-to-the-print", (135.5, 267.0), U1_REACH)
    assert way_back.back_to_the_print
    assert way_back.held_back_because is None


def test_a_spot_too_close_to_a_limit_goes_back_to_the_print_and_says_why() -> None:
    near_the_back = (135.5, U1_REACH.y_max - ROOM_FOR_THE_SLICERS_LIFT_MM + 1)
    way_back = way_back_for("straight-on", near_the_back, U1_REACH)
    assert way_back.back_to_the_print
    assert way_back.held_back_because is not None
    assert "closer than 30 mm" in way_back.held_back_because
    near_the_left = (U1_REACH.x_min + 5, 200.0)
    assert way_back_for("straight-on", near_the_left, U1_REACH).back_to_the_print


def test_with_no_spot_or_no_reach_it_goes_back_to_the_print_and_leaves_the_reason_to_parking() -> (
    None
):
    no_spot = way_back_for("straight-on", "the park spot's X 900 is outside 0 to 271", U1_REACH)
    no_reach = way_back_for("straight-on", (135.5, 267.0), None)
    assert no_spot.back_to_the_print and no_spot.held_back_because is None
    assert no_reach.back_to_the_print and no_reach.held_back_because is None


# The macro.


def test_the_macro_goes_back_to_the_print_unless_set_to_go_straight_on() -> None:
    # Its own default keeps the head going back, so the package alone changes nothing.
    assert "variable_return_to_print: 1" in MACRO_TEXT
    # Straight on only in absolute coordinates: in G91 the slicer's next X or Y would count from
    # the spot (a review, 2026-12-18).
    assert (
        "{% set straight_on = return_to_print == 0 and printer.gcode_move.absolute_coordinates %}"
        in GCODE
    )


def test_straight_on_takes_the_lift_off_at_the_spot_before_putting_the_state_back() -> None:
    # The head ends at the height the slicer thinks it is at, whatever its next line moves: a
    # slicer that printed on with X and Y only would otherwise print 2 mm in the air.
    branch = GCODE_LINES.index("{% elif straight_on %}")
    assert GCODE_LINES[branch + 1 : branch + 5] == [
        "G91",
        "G1 Z-{lift} F600",
        "G90",
        "RESTORE_GCODE_STATE NAME=li_park_shot",
    ]
    # The lift taken off is the lift that was made, clamped to the room above.
    assert "{% set lift = [lift_mm, room_above]|min %}" in GCODE
    assert GCODE.count("G1 Z{lift} F600") == 1


def test_the_way_back_script_sets_a_variable_the_macro_declares() -> None:
    declared = set(re.findall(r"^variable_(\w+):", MACRO_TEXT, flags=re.MULTILINE))
    assert STRAIGHT_ON == "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=return_to_print VALUE=0"
    assert BACK.endswith("VARIABLE=return_to_print VALUE=1")
    assert set(re.findall(r"VARIABLE=(\w+)", STRAIGHT_ON)) <= declared


def test_a_macro_from_0_4_0_reads_as_one_that_can_go_straight_on() -> None:
    newer = park_macro_in(
        answer_with({"park_at_layer": -1, "shot_requests": 0, "return_to_print": 0})
    )
    older = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0}))
    assert newer is not None and newer.can_go_straight_on and newer.goes_straight_on
    assert older is not None and not older.can_go_straight_on and not older.goes_straight_on


# The service holding the macro to the page.


def test_a_parked_print_sets_the_macro_straight_on_once() -> None:
    moonraker = StandInMoonraker()
    readings = [
        idle_with(macro_0_4_0(1)),
        printing_with(macro_0_4_0(1)),
        printing_with(macro_0_4_0(0)),
        printing_with(macro_0_4_0(0)),
    ]
    follower = follower_for(readings, StandInBox(), moonraker)
    follow(follower, len(readings))
    # Nothing while idle; once at the print's first reading; not again once the macro says 0.
    assert way_backs(moonraker) == [STRAIGHT_ON]
    parking = follower.snapshot()["parking"]
    assert parking["can_go_straight_on"] is True
    assert parking["way_back_held_because"] is None


def test_a_klipper_restart_mid_print_is_put_right_by_the_next_reading() -> None:
    moonraker = StandInMoonraker()
    # The restart puts the macro back to its default, 1.
    readings = [printing_with(macro_0_4_0(0)), printing_with(macro_0_4_0(1))]
    follow(follower_for(readings, StandInBox(), moonraker), len(readings))
    assert way_backs(moonraker) == [STRAIGHT_ON]


def test_back_to_the_print_chosen_sets_a_macro_left_straight_on_back() -> None:
    moonraker = StandInMoonraker()
    readings = [printing_with(macro_0_4_0(1)), printing_with(macro_0_4_0(0))]
    follow(follower_for(readings, StandInBox(), moonraker, BACK_TO_THE_PRINT), len(readings))
    assert way_backs(moonraker) == [BACK]


def test_a_spot_in_a_corner_keeps_the_head_going_back_and_the_page_is_told() -> None:
    moonraker = StandInMoonraker()
    readings = [printing_with(macro_0_4_0(1))]
    follower = follower_for(readings, StandInBox(), moonraker, CORNER)
    follow(follower, len(readings))
    assert way_backs(moonraker) == []
    held = follower.snapshot()["parking"]["way_back_held_because"]
    assert held is not None and "X 268, Y 333" in held


def test_with_parking_or_pictures_off_the_way_back_is_left_alone() -> None:
    for settings in (
        IntervalometerSettings(take_pictures=True),
        IntervalometerSettings(take_pictures=False, park_for_shots=True),
    ):
        moonraker = StandInMoonraker()
        readings = [printing_with(macro_0_4_0(1))]
        follow(follower_for(readings, StandInBox(), moonraker, settings), len(readings))
        assert way_backs(moonraker) == []


def test_a_macro_older_than_0_4_0_is_never_sent_the_way_back() -> None:
    # Klipper refuses a variable the macro does not declare.
    moonraker = StandInMoonraker()
    older = ParkMacroState(-1, 0, -1, 0, 0, 0, -1, 0)
    readings = [printing_with(older)]
    follower = follower_for(readings, StandInBox(), moonraker)
    follow(follower, len(readings))
    assert way_backs(moonraker) == []
    assert follower.snapshot()["parking"]["can_go_straight_on"] is False


def test_a_setting_that_did_not_go_through_is_tried_again_at_the_next_reading() -> None:
    # A Moonraker error counts as a refusal too (Klippy not ready, say), so nothing is given up.
    moonraker = StandInMoonraker((SCRIPT_REFUSED, "Klippy not ready"))
    readings = [printing_with(macro_0_4_0(1)), printing_with(macro_0_4_0(1))]
    follow(follower_for(readings, StandInBox(), moonraker), len(readings))
    assert way_backs(moonraker) == [STRAIGHT_ON, STRAIGHT_ON]


def test_a_macro_left_going_back_when_straight_on_is_wanted_still_parks() -> None:
    # Going back is what every macro did before 0.4.0: safe, so the pictures stay parked.
    moonraker = StandInMoonraker((SCRIPT_UNANSWERED, "timed out"))
    follower = follower_for([printing_with(macro_0_4_0(1))], StandInBox(), moonraker)
    follow(follower, 1)
    assert not follower.parked.straight_on_unwanted


def test_while_the_macro_goes_straight_on_against_the_choice_nothing_is_parked() -> None:
    # Left at 0 by a print before, the setting back to the print not taken: a park now would
    # leave the head at the spot for a slicer that may print on from there.
    moonraker = StandInMoonraker((SCRIPT_REFUSED, "Klippy not ready"))
    readings = [printing_with(macro_0_4_0(0)), printing_with(macro_0_4_0(0))]
    follower = follower_for(readings, StandInBox(), moonraker, BACK_TO_THE_PRINT)
    follow(follower, len(readings))
    assert moonraker.armed_layers() == []
    assert way_backs(moonraker) == [BACK, BACK]
    assert follower.snapshot()["parking"]["problem"] == STRAIGHT_ON_UNWANTED


def test_a_spot_near_an_edge_is_not_parked_while_the_macro_still_goes_straight_on() -> None:
    moonraker = StandInMoonraker((SCRIPT_REFUSED, "Klippy not ready"))
    follower = follower_for([printing_with(macro_0_4_0(0))], StandInBox(), moonraker, CORNER)
    follow(follower, 1)
    assert moonraker.armed_layers() == []
    assert follower.parked.straight_on_unwanted


def test_a_self_arming_macro_is_stopped_when_it_cannot_be_sent_back_to_the_print() -> None:
    moonraker = StandInMoonraker()
    settings = ChangingSettings(PARKED)
    readings = [printing_with(macro_0_4_0(0)), printing_with(macro_0_4_0(0))]
    supply = iter(readings)
    follower = PrintFollower(
        lambda: next(supply), StandInBox(), settings, None, Clocks(wall=lambda: 1000.0)
    )
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follower.follow_once()
    assert arms_itself(follower)
    settings.now = BACK_TO_THE_PRINT
    moonraker.outcome = (SCRIPT_REFUSED, "Klippy not ready")
    follower.follow_once()
    assert not arms_itself(follower)
    assert moonraker.scripts[-2:] == [BACK, disarming_script()]


def test_a_choice_changed_mid_print_reaches_the_macro_at_the_next_reading() -> None:
    moonraker = StandInMoonraker()
    settings = ChangingSettings(PARKED)
    readings = [printing_with(macro_0_4_0(1)), printing_with(macro_0_4_0(0))]
    supply = iter(readings)
    follower = PrintFollower(
        lambda: next(supply), StandInBox(), settings, None, Clocks(wall=lambda: 1000.0)
    )
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follower.follow_once()
    settings.now = BACK_TO_THE_PRINT
    follower.follow_once()
    assert way_backs(moonraker) == [STRAIGHT_ON, BACK]


# The page.


def test_the_way_back_is_a_plan_setting_with_both_choices_and_its_line() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<select id="park-way-back">' in page
    for choice in WAYS_BACK:
        assert f'<option value="{choice}">' in page
    assert 'park_way_back: "text"' in page
    assert '"park_dwell_s", "park_way_back",' in page
    assert '<p id="park-way-back-state" class="hint" hidden></p>' in page
    assert "update layer-intervalometer-park to 0.4.0" in page


def test_what_was_said_of_the_last_prints_spot_is_cleared_between_prints() -> None:
    # A spot moved while idle must not keep the old print's "Not straight on" line.
    readings = [printing_with(macro_0_4_0(1)), idle_with(macro_0_4_0(1))]
    follower = follower_for(readings, StandInBox(), StandInMoonraker(), CORNER)
    follow(follower, 1)
    assert follower.snapshot()["parking"]["way_back_held_because"] is not None
    follow(follower, 1)
    assert follower.snapshot()["parking"]["way_back_held_because"] is None


def test_a_spot_moved_inward_mid_print_goes_back_while_the_macro_holds_the_old_one() -> None:
    moonraker = StandInMoonraker()
    settings = ChangingSettings(CORNER)
    parks_at_the_corner = ParkMacroState(3, 1, 2, 1, 1, 1, 2, 0, 1, spot=(268.0, 333.0))
    supply = iter([printing_with(parks_at_the_corner), printing_with(parks_at_the_corner)])
    follower = PrintFollower(
        lambda: next(supply), StandInBox(), settings, None, Clocks(wall=lambda: 1000.0)
    )
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follower.follow_once()
    settings.now = PARKED
    follower.follow_once()
    assert STRAIGHT_ON not in way_backs(moonraker)
    assert "X 268" in follower.snapshot()["parking"]["way_back_held_because"]


def test_the_macros_own_spot_is_asked_for_and_read() -> None:
    assert "park_x" in PARK_MACRO_QUERY and "park_y" in PARK_MACRO_QUERY
