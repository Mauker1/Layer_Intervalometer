# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Parked shots through the print follower: readings in, arming scripts and pictures out.

The macro's side is played by the readings: after an arming, a reading whose `shot_requests` went
up and whose `parked_layer` names the layer is what the macro leaves when it has parked
(DESIGN.md 4.10). The layer numbers follow Snapmaker Orca's cube of 2026-11-29: the macro is
called with `LAYER=k` while `print_stats` still says layer k.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from layer_intervalometer.clocks import Clocks
from layer_intervalometer.moonraker import MoonrakerReading
from layer_intervalometer.moonraker_script import SCRIPT_RAN, SCRIPT_REFUSED
from layer_intervalometer.park_arming import (
    builtin_parks_script,
    builtin_settle_script,
    frames_in_place_script,
    no_builtin_parks_script,
)
from layer_intervalometer.park_macro import END_LINE, ParkMacroState
from layer_intervalometer.parked_shots import (
    MACRO_RESET,
    NO_MACRO,
    NO_REACH,
    NOT_CALLED,
    NOT_CALLED_AT_THE_END,
)
from layer_intervalometer.print_follower import FOLLOWING_POLL_S, PARKED_POLL_S, PrintFollower
from layer_intervalometer.print_status import PrintStatus
from layer_intervalometer.printer_reach import PrinterReach
from layer_intervalometer.settings import IntervalometerSettings

CUBE = "example-cube.gcode"
U1_REACH = PrinterReach(0.0, 271.0, 0.0, 335.0, 267.0)
PARKED = IntervalometerSettings(take_pictures=True, park_for_shots=True)
DISARMED_MACRO = ParkMacroState(-1, 0, -1)
ARMING_LAYER = "VARIABLE=park_at_layer VALUE="


def at(
    layer: int | None,
    macro: ParkMacroState | None = DISARMED_MACRO,
    state: str = "printing",
    total: int = 6,
) -> MoonrakerReading:
    status = PrintStatus(state, CUBE, layer, None if layer is None else total)
    return MoonrakerReading(status, park_macro=macro)


def parked(requests: int, layer: int) -> ParkMacroState:
    return ParkMacroState(-1, requests, layer)


STANDBY = MoonrakerReading(PrintStatus("standby", "", None, None), park_macro=DISARMED_MACRO)


class StandInBox:
    def __init__(self) -> None:
        self.occasions: list[str] = []

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        self.occasions.append(occasion)
        return {"outcome": "fired", "outputs": {"cable": "ok"}, "shot": len(self.occasions)}


class StandInMoonraker:
    """Notes every script and answers each with the same outcome."""

    def __init__(self, outcome: tuple[str, str] = (SCRIPT_RAN, "")) -> None:
        self.outcome = outcome
        self.scripts: list[str] = []

    def run(self, script: str) -> tuple[str, str]:
        self.scripts.append(script)
        return self.outcome

    def armed_layers(self) -> list[str]:
        return [
            line.split(ARMING_LAYER)[1]
            for script in self.scripts
            for line in script.splitlines()
            if ARMING_LAYER in line
        ]


def follower_for(
    readings: list[MoonrakerReading],
    box: StandInBox,
    moonraker: StandInMoonraker,
    settings: IntervalometerSettings = PARKED,
    reach: PrinterReach | None = U1_REACH,
) -> PrintFollower:
    supply: Iterator[MoonrakerReading] = iter(readings)
    follower = PrintFollower(
        lambda: next(supply), box, lambda: settings, None, Clocks(wall=lambda: 1000.0)
    )
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: reach
    return follower


def follow(follower: PrintFollower, rounds: int) -> list[float]:
    return [follower.follow_once() for _ in range(rounds)]


def test_each_layer_picture_waits_for_the_park_and_the_ends_are_not_parked() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None),
        at(0),
        at(0, parked(1, 0)),
        at(1, parked(1, 0)),
        at(2, parked(2, 1)),
        at(2, parked(2, 1), state="complete"),
    ]
    follower = follower_for(readings, box, moonraker)
    polls = follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot", "layer 1 shot", "last shot (complete)"]
    assert moonraker.armed_layers() == ["0", "1", "2"]
    # Fast while a park is armed, so the picture lands inside the macro's wait.
    assert polls[2] == PARKED_POLL_S
    assert polls[3] == FOLLOWING_POLL_S
    assert follower.snapshot()["parking"] == {
        "macro_installed": True,
        "macro_arms_itself": False,
        "armed_for_layer": None,
        "parks": 2,
        "problem": None,
        "can_go_straight_on": False,
        "way_back_held_because": None,
    }


def test_the_spot_is_the_back_of_the_bed_unless_one_is_typed() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    follow(follower_for([STANDBY, at(None), at(0)], box, moonraker), 3)
    assert "VARIABLE=park_x VALUE=135.5" in moonraker.scripts[0]
    assert "VARIABLE=park_y VALUE=267.0" in moonraker.scripts[0]


def test_a_print_that_passes_the_layer_without_parking_gets_its_picture_anyway() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    follower = follower_for([STANDBY, at(None), at(0), at(1)], box, moonraker)
    follow(follower, 4)
    assert box.occasions == ["layer 0 shot"]
    # Layer 1 is armed again: the next layer may well park.
    assert moonraker.armed_layers() == ["0", "1"]
    assert follower.parked.problem == NOT_CALLED


def test_with_no_macro_on_the_printer_pictures_are_taken_where_the_head_is() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [STANDBY, at(None, None), at(0, None), at(1, None)]
    follower = follower_for(readings, box, moonraker)
    follow(follower, 4)
    assert box.occasions == ["layer 0 shot", "layer 1 shot"]
    assert moonraker.scripts == []
    assert follower.parked.problem == NO_MACRO
    assert follower.snapshot()["parking"]["macro_installed"] is False


def test_a_refused_arming_takes_the_picture_at_once_and_says_why() -> None:
    box = StandInBox()
    moonraker = StandInMoonraker((SCRIPT_REFUSED, "Unknown command"))
    follower = follower_for([STANDBY, at(None), at(0)], box, moonraker)
    follow(follower, 3)
    assert box.occasions == ["layer 0 shot"]
    assert follower.parked.problem == "the printer refused to arm the park: Unknown command"


def test_an_unreadable_reach_or_a_spot_out_of_reach_parks_nothing() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    unread = follower_for([STANDBY, at(None), at(0)], box, moonraker, reach=None)
    follow(unread, 3)
    assert box.occasions == ["layer 0 shot"]
    assert unread.parked.problem == NO_REACH
    out_of_reach = IntervalometerSettings(take_pictures=True, park_for_shots=True, park_x=300.0)
    follower = follower_for([STANDBY, at(None), at(0)], box, moonraker, out_of_reach)
    follow(follower, 3)
    assert moonraker.scripts == []
    assert follower.parked.problem == "the park spot's X 300 is outside 0 to 271"


def test_a_klipper_restart_while_armed_takes_the_picture_where_the_head_is() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    follower = follower_for([STANDBY, at(None), at(0), at(0, None)], box, moonraker)
    follow(follower, 4)
    assert box.occasions == ["layer 0 shot"]
    assert follower.parked.problem == MACRO_RESET


def test_a_park_left_armed_by_an_earlier_print_is_disarmed_when_a_print_starts() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    left_armed = ParkMacroState(5, 3, 4)
    follower = follower_for([STANDBY, at(None, left_armed)], box, moonraker)
    follow(follower, 2)
    assert moonraker.scripts == [
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_at_layer VALUE=-1"
    ]


def test_with_parking_off_nothing_is_sent_and_pictures_are_as_before() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    settings = IntervalometerSettings(take_pictures=True)
    follower = follower_for([STANDBY, at(None), at(0), at(1)], box, moonraker, settings)
    follow(follower, 4)
    assert box.occasions == ["layer 0 shot", "layer 1 shot"]
    assert moonraker.scripts == []


def test_with_pictures_off_nothing_is_armed() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    settings = IntervalometerSettings(take_pictures=False, park_for_shots=True)
    follow(follower_for([STANDBY, at(None), at(0), at(1)], box, moonraker, settings), 4)
    assert box.occasions == []
    assert moonraker.scripts == []


# A two-layer print as Snapmaker Orca slices it: the Timelapse G-code is called with LAYER=0 and
# LAYER=1, the top layer (print_stats 2) has no call of its own, and the End G-code line calls
# LAYER=2, the layer count.
def two_layers(*steps: tuple[int, ParkMacroState]) -> list[MoonrakerReading]:
    return [STANDBY, at(None)] + [at(layer, macro, total=2) for layer, macro in steps]


def test_the_end_frame_is_parked_when_the_end_gcode_calls_the_macro() -> None:
    # On his U1 (2026-11-30) the end frame came after the end G-code had dropped the bed.
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = two_layers(
        (0, DISARMED_MACRO), (1, parked(1, 0)), (2, parked(2, 1)), (2, parked(3, 2))
    ) + [at(2, parked(3, 2), state="complete", total=2)]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot", "layer 1 shot", "last shot (complete)"]
    assert moonraker.armed_layers() == ["0", "1", "2"]
    assert follower.parked.problem is None


def test_without_the_end_gcode_line_the_end_frame_is_taken_at_the_end_and_says_why() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = two_layers((0, DISARMED_MACRO), (1, parked(1, 0)), (2, parked(2, 1))) + [
        at(2, parked(2, 1), state="complete", total=2)
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot", "layer 1 shot", "last shot (complete)"]
    assert follower.parked.problem == NOT_CALLED_AT_THE_END
    assert END_LINE in NOT_CALLED_AT_THE_END


def test_the_end_frame_is_armed_on_the_top_layer_even_when_no_layer_picture_is_due() -> None:
    # Every 2 layers: the top layer, 3, takes no layer picture, so the end frame arms alone.
    box, moonraker = StandInBox(), StandInMoonraker()
    every_two = IntervalometerSettings(take_pictures=True, park_for_shots=True, every_n_layers=2)
    readings = [STANDBY, at(None)] + [
        at(0, DISARMED_MACRO, total=3),
        at(1, parked(1, 0), total=3),
        at(2, parked(1, 0), total=3),
        at(3, parked(2, 2), total=3),
        at(3, parked(3, 3), total=3),
        at(3, parked(3, 3), state="complete", total=3),
    ]
    follower = follower_for(readings, box, moonraker, settings=every_two)
    follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot", "layer 2 shot", "last shot (complete)"]
    assert moonraker.armed_layers() == ["0", "2", "3"]


def test_without_the_end_frame_setting_nothing_is_armed_for_the_end() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    no_end = IntervalometerSettings(
        take_pictures=True, park_for_shots=True, every_n_layers=2, frame_at_print_end=False
    )
    readings = [STANDBY, at(None)] + [
        at(0, DISARMED_MACRO, total=3),
        at(1, parked(1, 0), total=3),
        at(2, parked(1, 0), total=3),
        at(3, parked(2, 2), total=3),
        at(3, parked(2, 2), state="complete", total=3),
    ]
    follow(follower_for(readings, box, moonraker, settings=no_end), len(readings))
    assert moonraker.armed_layers() == ["0", "2"]
    assert box.occasions == ["layer 0 shot", "layer 2 shot"]


# Since 0.1.0, a macro that arms itself (park 0.1.0). Its state as the readings show it: the layer
# it has armed itself for, its parks so far, the layer of the last one, its step, and the parks
# the service has acknowledged.
def arming_itself(
    park_at: int, requests: int, parked_layer: int, every: int = 1, taken: int = 0
) -> ParkMacroState:
    return ParkMacroState(park_at, requests, parked_layer, every, taken)


NEWER_DISARMED = arming_itself(-1, 0, -1, every=0)
ACKNOWLEDGED = "VARIABLE=shots_taken VALUE="
DISARMING = "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_at_layer VALUE=-1"


def acknowledged(moonraker: StandInMoonraker) -> list[str]:
    return [
        script.split(ACKNOWLEDGED)[1]
        for script in moonraker.scripts
        if script.count("\n") == 0 and ACKNOWLEDGED in script
    ]


class ChangingSettings:
    """Settings the test can change between two rounds, as the page does."""

    def __init__(self, settings: IntervalometerSettings) -> None:
        self.now = settings

    def __call__(self) -> IntervalometerSettings:
        return self.now


def test_short_layers_each_get_their_park_once_the_macro_arms_itself() -> None:
    # The Christmas tree's top (2026-12-05): layers of a few seconds, and a service busy with one
    # picture while the next layer came and went. Armed once, the macro parked them all; a
    # reading that finds two parks takes one picture and counts the other as a park unseen.
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None, NEWER_DISARMED),
        at(0, NEWER_DISARMED),
        at(1, arming_itself(1, 1, 0)),
        at(3, arming_itself(3, 3, 2, taken=1)),
        at(4, arming_itself(4, 4, 3, taken=3)),
        at(4, arming_itself(4, 4, 3, taken=4), state="complete"),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert moonraker.armed_layers() == ["0", "-1"]
    assert "VARIABLE=park_every VALUE=1" in moonraker.scripts[0]
    assert "VARIABLE=shots_taken VALUE=0" in moonraker.scripts[0]
    assert acknowledged(moonraker) == ["1", "3", "4"]
    assert box.occasions == ["layer 0 shot", "layer 2 shot", "layer 3 shot", "last shot (complete)"]
    printed = follower.snapshot()["prints"][-1]
    assert printed["missed"] == {"park-unseen": 1}
    # Pictures were on all along: no shot was due "while pictures were off" (0.6.0; until then
    # every due layer was counted there once the macro armed itself, 133 of the cone's 134
    # shots on 2026-12-11).
    assert printed["pictures_off"] == 0
    # Disarmed when the print ended, so it parks nothing in a print the service does not follow.
    assert moonraker.scripts[-1] == DISARMING


def test_a_macro_that_stopped_arming_itself_is_armed_again_at_once() -> None:
    # It stops after a few parks nobody acknowledged (here three, with one picture taken); the
    # same reading's layer is due, so the service arms it again there and then.
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None, NEWER_DISARMED),
        at(0, NEWER_DISARMED),
        at(1, arming_itself(-1, 3, 2)),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert moonraker.armed_layers() == ["0", "1"]
    assert box.occasions == ["layer 2 shot"]
    assert follower.snapshot()["prints"][-1]["missed"] == {"park-unseen": 2}
    assert follower.parked.covers_every_due_layer


def test_switching_pictures_off_mid_print_disarms_a_macro_that_arms_itself() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    settings = ChangingSettings(PARKED)
    readings = [
        STANDBY,
        at(None, NEWER_DISARMED),
        at(0, NEWER_DISARMED),
        at(1, arming_itself(1, 0, -1)),
    ]
    supply: Iterator[MoonrakerReading] = iter(readings)
    follower = PrintFollower(lambda: next(supply), box, settings, None, Clocks(wall=lambda: 1000.0))
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follow(follower, 3)
    settings.now = IntervalometerSettings(take_pictures=False, park_for_shots=True)
    follower.follow_once()
    assert moonraker.scripts[-1] == DISARMING
    assert not follower.parked.covers_every_due_layer


def test_every_three_layers_the_end_frame_replaces_a_park_set_past_the_top() -> None:
    # After its park at layer 3 the macro sets itself for 6, past a top layer of 5: the End
    # G-code's call would not park, so on the top layer the end frame is armed in its place.
    box, moonraker = StandInBox(), StandInMoonraker()
    every_three = IntervalometerSettings(take_pictures=True, park_for_shots=True, every_n_layers=3)
    readings = [STANDBY, at(None, NEWER_DISARMED, total=5)] + [
        at(0, NEWER_DISARMED, total=5),
        at(1, arming_itself(3, 1, 0, every=3), total=5),
        at(4, arming_itself(6, 2, 3, every=3, taken=1), total=5),
        at(5, arming_itself(6, 2, 3, every=3, taken=2), total=5),
    ]
    follower = follower_for(readings, box, moonraker, settings=every_three)
    follow(follower, len(readings))
    assert moonraker.armed_layers() == ["0", "5"]
    assert "VARIABLE=park_every VALUE=0" in moonraker.scripts[-1]
    assert box.occasions == ["layer 0 shot", "layer 3 shot"]


def test_with_a_macro_older_than_0_1_0_parking_is_one_at_a_time_and_the_page_says_so() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    follower = follower_for([STANDBY, at(None), at(0)], box, moonraker)
    follow(follower, 3)
    assert "park_every" not in moonraker.scripts[0]
    assert not follower.parked.covers_every_due_layer
    assert follower.snapshot()["parking"]["macro_arms_itself"] is False


# Since 0.3.0, a macro that takes the frames of the printer's own timelapse (park 0.3.0,
# DESIGN.md 4.10): its `park_for_builtin` as the readings show it, 0 or 1.
def builtin_macro(flag: int, park_at: int = -1, requests: int = 0) -> ParkMacroState:
    return ParkMacroState(park_at, requests, -1, 0, 0, flag)


def with_builtin(
    layer: int | None, macro: ParkMacroState | None, state: str = "printing", recording: bool = True
) -> MoonrakerReading:
    status = PrintStatus(state, CUBE, layer, None if layer is None else 6)
    return MoonrakerReading(status, park_macro=macro, builtin_timelapse=recording)


BUILTIN_ON = builtin_parks_script((135.5, 267.0), 2.0, 1.5)
BUILTIN_OFF = no_builtin_parks_script()
IDLE_WITH_THE_FLAG_DOWN = MoonrakerReading(
    PrintStatus("standby", "", None, None), park_macro=builtin_macro(0), builtin_timelapse=False
)


def test_a_print_with_parked_pictures_parks_every_built_in_frame_until_it_ends() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        IDLE_WITH_THE_FLAG_DOWN,
        with_builtin(None, builtin_macro(0)),
        with_builtin(None, builtin_macro(1)),
        with_builtin(None, builtin_macro(1), state="complete"),
        IDLE_WITH_THE_FLAG_DOWN,
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    # Set once, as the print starts, with the spot and the lift the pictures park at; put back
    # once, as it ends. The flag at 1 already is not set again.
    assert moonraker.scripts == [BUILTIN_ON, BUILTIN_OFF]


def test_the_built_in_frames_are_parked_from_the_first_layer_on_with_no_picture_due() -> None:
    # Every 3 layers: layer 1 takes no picture, but its built-in frame is parked all the same.
    box, moonraker = StandInBox(), StandInMoonraker()
    every_three = IntervalometerSettings(take_pictures=True, park_for_shots=True, every_n_layers=3)
    readings = [IDLE_WITH_THE_FLAG_DOWN, with_builtin(None, builtin_macro(0))]
    follow(follower_for(readings, box, moonraker, settings=every_three), len(readings))
    assert moonraker.scripts == [BUILTIN_ON]
    assert box.occasions == []


def test_with_parking_or_pictures_off_the_built_in_frames_stay_in_place() -> None:
    for settings in (
        IntervalometerSettings(take_pictures=True),
        IntervalometerSettings(take_pictures=False, park_for_shots=True),
    ):
        box, moonraker = StandInBox(), StandInMoonraker()
        readings = [IDLE_WITH_THE_FLAG_DOWN, with_builtin(None, builtin_macro(0))]
        follow(follower_for(readings, box, moonraker, settings), len(readings))
        assert moonraker.scripts == []


def test_a_flag_left_up_by_a_print_the_service_did_not_follow_is_put_back() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    left_up = MoonrakerReading(
        PrintStatus("standby", "", None, None), park_macro=builtin_macro(1)
    )
    follow(follower_for([left_up], box, moonraker), 1)
    assert moonraker.scripts == [BUILTIN_OFF]


def test_switching_parking_off_mid_print_puts_the_built_in_frames_back_in_place() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    settings = ChangingSettings(PARKED)
    readings = [
        IDLE_WITH_THE_FLAG_DOWN,
        with_builtin(None, builtin_macro(0)),
        with_builtin(None, builtin_macro(1)),
    ]
    supply: Iterator[MoonrakerReading] = iter(readings)
    follower = PrintFollower(lambda: next(supply), box, settings, None, Clocks(wall=lambda: 1000.0))
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follow(follower, 2)
    settings.now = IntervalometerSettings(take_pictures=True)
    follower.follow_once()
    assert moonraker.scripts == [BUILTIN_ON, BUILTIN_OFF]


# Since 0.6.3 (his call, 2026-12-13, on a tester's report): the page chooses which of the
# built-in frames are parked. Every frame is the default, above.
ON_PICTURE_LAYERS = IntervalometerSettings(
    take_pictures=True, park_for_shots=True, builtin_frames="picture-layers"
)
NEVER_PARKED = IntervalometerSettings(
    take_pictures=True, park_for_shots=True, builtin_frames="in-place"
)
SETTLE = builtin_settle_script(1.5)
IN_PLACE_ON = frames_in_place_script(True)
IN_PLACE_OFF = frames_in_place_script(False)


def macro_0_3_4(park_flag: int, in_place: int) -> ParkMacroState:
    return ParkMacroState(-1, 0, -1, 0, 0, park_flag, None, in_place)


def idle_with(macro: ParkMacroState) -> MoonrakerReading:
    status = PrintStatus("standby", "", None, None)
    return MoonrakerReading(status, park_macro=macro, builtin_timelapse=False)


def test_frames_on_picture_layers_only_leave_the_flag_down_and_send_the_settle_once_a_print() -> (
    None
):
    box, moonraker = StandInBox(), StandInMoonraker()
    down = macro_0_3_4(0, 0)
    readings = [
        idle_with(down),
        with_builtin(None, down),
        with_builtin(None, down),
        with_builtin(None, down, state="complete"),
        idle_with(down),
        with_builtin(None, down),
    ]
    follow(follower_for(readings, box, moonraker, ON_PICTURE_LAYERS), len(readings))
    # No park for a frame alone: the frames on a picture's layer are taken at its park, after
    # the settle; the next print gets the settle again.
    assert moonraker.scripts == [SETTLE, SETTLE]


def test_frames_never_parked_are_kept_in_place_for_the_print_and_put_back_after() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        idle_with(macro_0_3_4(0, 0)),
        with_builtin(None, macro_0_3_4(0, 0)),
        with_builtin(None, macro_0_3_4(0, 1)),
        with_builtin(None, macro_0_3_4(0, 1), state="complete"),
        idle_with(macro_0_3_4(0, 0)),
    ]
    follow(follower_for(readings, box, moonraker, NEVER_PARKED), len(readings))
    assert moonraker.scripts == [IN_PLACE_ON, IN_PLACE_OFF]


def test_a_macro_older_than_0_3_4_asked_for_no_parked_frame_parks_those_on_picture_layers() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [IDLE_WITH_THE_FLAG_DOWN, with_builtin(None, builtin_macro(0))]
    follower = follower_for(readings, box, moonraker, NEVER_PARKED)
    follow(follower, len(readings))
    # Klipper refuses a variable the macro does not declare, so builtin_in_place is never sent.
    assert moonraker.scripts == [SETTLE]
    assert follower.snapshot()["builtin_timelapse"]["can_keep_frames_in_place"] is False


def test_a_choice_changed_mid_print_moves_the_macro_from_one_to_the_other() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    settings = ChangingSettings(PARKED)
    readings = [
        idle_with(macro_0_3_4(0, 0)),
        with_builtin(None, macro_0_3_4(0, 0)),
        with_builtin(None, macro_0_3_4(1, 0)),
    ]
    supply: Iterator[MoonrakerReading] = iter(readings)
    follower = PrintFollower(lambda: next(supply), box, settings, None, Clocks(wall=lambda: 1000.0))
    follower.parked.run_script = moonraker.run
    follower.parked.read_reach = lambda: U1_REACH
    follow(follower, 2)
    settings.now = NEVER_PARKED
    follower.follow_once()
    assert moonraker.scripts == [BUILTIN_ON, BUILTIN_OFF, IN_PLACE_ON]


def test_a_refused_flag_is_asked_once_a_print_and_a_spot_out_of_reach_sets_none() -> None:
    box = StandInBox()
    moonraker = StandInMoonraker((SCRIPT_REFUSED, "Unknown variable"))
    readings = [IDLE_WITH_THE_FLAG_DOWN] + [with_builtin(None, builtin_macro(0))] * 3
    follow(follower_for(readings, box, moonraker), len(readings))
    assert moonraker.scripts == [BUILTIN_ON]
    unreached = StandInMoonraker()
    follow(follower_for(readings, box, unreached, reach=None), len(readings))
    assert unreached.scripts == []


def test_a_macro_older_than_0_3_0_is_never_sent_the_flag() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        MoonrakerReading(STANDBY.status, park_macro=NEWER_DISARMED, builtin_timelapse=False),
        with_builtin(None, NEWER_DISARMED),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert moonraker.scripts == []
    assert follower.snapshot()["builtin_timelapse"] == {
        "recording": True,
        "macro_takes_its_frames": False,
        "parks_for_it": False,
        "can_keep_frames_in_place": False,
    }


def test_the_snapshot_says_whether_the_printers_own_timelapse_records() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [IDLE_WITH_THE_FLAG_DOWN, with_builtin(None, builtin_macro(0)), STANDBY]
    follower = follower_for(readings, box, moonraker)
    follower.follow_once()
    assert follower.snapshot()["builtin_timelapse"]["recording"] is False
    follower.follow_once()
    assert follower.snapshot()["builtin_timelapse"] == {
        "recording": True,
        "macro_takes_its_frames": True,
        "parks_for_it": False,
        "can_keep_frames_in_place": False,
    }
    # A printer with no timelapse of its own: nothing for the page to say.
    follower.follow_once()
    assert follower.snapshot()["builtin_timelapse"]["recording"] is None


# Since 0.3.3, a macro that notes each call's LAYER in `called_layer` (park 0.3.3, DESIGN.md
# 4.10), armed for the call after the latest one. The two slicers' orders, from their 15-layer
# cubes of 2026-12-09: Snapmaker Orca 2.4.2 calls `LAYER=k` between the printer's layers k and
# k+1 (and `LAYER=0` before the first layer); mainline OrcaSlicer 2.5.3 calls `LAYER=k-1` there,
# after the layer it just printed, and nothing before the first layer.
def noting(
    park_at: int, requests: int, parked_layer: int, called: int, every: int = 1, taken: int = 0
) -> ParkMacroState:
    return ParkMacroState(park_at, requests, parked_layer, every, taken, None, called)


# Idle after an earlier print whose last call was LAYER=5.
LEFT_FROM_AN_EARLIER_PRINT = noting(-1, 0, -1, called=5, every=0)
NO_CALLS_YET = "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=called_layer VALUE=-1"


def test_snapmaker_orcas_order_parks_each_layer_at_its_own_change() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None, LEFT_FROM_AN_EARLIER_PRINT, total=3),
        # The service's reset has not reached this reading yet: the 5 is left over.
        at(0, LEFT_FROM_AN_EARLIER_PRINT, total=3),
        at(0, noting(1, 1, 0, called=-1), total=3),
        at(1, noting(1, 1, 0, called=0, taken=1), total=3),
        at(1, noting(2, 2, 1, called=0, taken=1), total=3),
        at(2, noting(2, 2, 1, called=1, taken=2), total=3),
        at(2, noting(3, 3, 2, called=1, taken=2), total=3),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert NO_CALLS_YET in moonraker.scripts
    assert moonraker.armed_layers() == ["0"]
    assert box.occasions == ["layer 0 shot", "layer 1 shot", "layer 2 shot"]
    assert follower.parked.problem is None


def test_mainline_orcaslicers_order_parks_each_layer_at_the_same_change() -> None:
    # Armed by the printer's layer number this print lost every park ({layer_num}) or the first
    # ({layer_num + 1}): a tester's prints, 2026-12-08 and 2026-12-09.
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None, noting(-1, 0, -1, called=-1, every=0), total=3),
        at(0, noting(-1, 0, -1, called=-1, every=0), total=3),
        # Layer 1 prints with no call yet: the park armed for LAYER=0 is still to come.
        at(1, noting(0, 0, -1, called=-1), total=3),
        at(1, noting(1, 1, 0, called=-1), total=3),
        at(2, noting(1, 1, 0, called=0, taken=1), total=3),
        at(2, noting(2, 2, 1, called=0, taken=1), total=3),
        at(3, noting(2, 2, 1, called=1, taken=2), total=3),
        at(3, noting(3, 3, 2, called=1, taken=2), total=3),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert moonraker.armed_layers() == ["0"]
    # Each picture is recorded at the parked call's LAYER, the slicer's number for the layer just
    # printed: the printer's layer is no guide, it has already gone up when the count is read.
    assert box.occasions == ["layer 0 shot", "layer 1 shot", "layer 2 shot"]
    assert follower.parked.problem is None


def test_with_no_calls_at_all_the_picture_comes_two_layers_on_and_says_why() -> None:
    # The slicer line is missing: the macro never notes a call. A mainline file's park may come
    # at the end of the printer's next layer, so it is given up one layer later than before.
    box, moonraker = StandInBox(), StandInMoonraker()
    never_called = noting(-1, 0, -1, called=-1, every=0)
    readings = [
        STANDBY,
        at(None, never_called),
        at(0, never_called),
        at(1, noting(0, 0, -1, called=-1)),
        at(2, noting(0, 0, -1, called=-1)),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot"]
    assert follower.parked.problem == NOT_CALLED


def test_a_later_call_gone_by_without_the_park_gives_it_up_at_once() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [
        STANDBY,
        at(None, noting(-1, 0, -1, called=-1, every=0)),
        at(0, noting(-1, 0, -1, called=-1, every=0)),
        # Calls 0 and 1 went by and the count never went up.
        at(1, noting(0, 0, -1, called=1)),
    ]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert box.occasions == ["layer 0 shot"]
    assert follower.parked.problem == NOT_CALLED


def test_an_older_macro_gets_no_reset_and_is_armed_by_the_printers_layer() -> None:
    box, moonraker = StandInBox(), StandInMoonraker()
    readings = [STANDBY, at(None, NEWER_DISARMED), at(0, NEWER_DISARMED), at(1, NEWER_DISARMED)]
    follower = follower_for(readings, box, moonraker)
    follow(follower, len(readings))
    assert NO_CALLS_YET not in moonraker.scripts
    assert follower.parked.problem == NOT_CALLED


def test_in_mainline_orcaslicers_order_the_top_layers_park_leads_into_the_end_frame() -> None:
    # OrcaSlicer 2.5.3's cube with the End G-code line (2026-12-09): the top layer is reached
    # before its own call, LAYER=14, which comes a few lines before the End G-code's LAYER=15.
    # Every 2 layers the macro would arm itself past the end after LAYER=14; armed on the top
    # layer with a step of 1, it parks LAYER=14 and then the end frame.
    box, moonraker = StandInBox(), StandInMoonraker()
    every_two = IntervalometerSettings(take_pictures=True, park_for_shots=True, every_n_layers=2)
    readings = [
        STANDBY,
        at(None, noting(-1, 0, -1, called=-1, every=0), total=3),
        at(0, noting(-1, 0, -1, called=-1, every=0), total=3),
        at(1, noting(0, 0, -1, called=-1, every=2), total=3),
        at(1, noting(2, 1, 0, called=-1, every=2), total=3),
        at(2, noting(2, 1, 0, called=0, every=2, taken=1), total=3),
        at(3, noting(2, 1, 0, called=1, every=2, taken=1), total=3),
        at(3, noting(3, 2, 2, called=1, every=1, taken=1), total=3),
        at(3, noting(4, 3, 3, called=2, every=1, taken=2), total=3),
        at(3, noting(4, 3, 3, called=3, every=1, taken=3), state="complete", total=3),
    ]
    follower = follower_for(readings, box, moonraker, settings=every_two)
    follow(follower, len(readings))
    led = [script for script in moonraker.scripts if "VARIABLE=park_every VALUE=1" in script]
    assert len(led) == 1 and led[0].endswith("VARIABLE=park_at_layer VALUE=2")
    assert box.occasions == ["layer 0 shot", "layer 2 shot", "last shot (complete)"]
    assert follower.parked.problem is None
