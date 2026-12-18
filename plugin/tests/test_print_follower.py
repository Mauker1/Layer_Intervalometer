# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Following whole prints: readings in, shots asked of a stand-in box, the record out.

The readings are the U1's sequences from DESIGN.md 4.4, as in `test_print_tracker.py`.
"""

from __future__ import annotations

import dataclasses
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from layer_intervalometer.clocks import Clocks
from layer_intervalometer.job_history import EndingLookup, no_lookup
from layer_intervalometer.moonraker import KLIPPER_NOT_READY, UNREACHABLE, MoonrakerReading
from layer_intervalometer.print_follower import (
    FOLLOWING_POLL_S,
    IDLE_POLL_S,
    NOT_ASKED_YET,
    PrintFollower,
)
from layer_intervalometer.print_status import PrintStatus
from layer_intervalometer.settings import IntervalometerSettings

CUBE = "example-cube.gcode"
STANDBY = MoonrakerReading(PrintStatus("standby", "", None, None))
NOT_READY = MoonrakerReading(None, KLIPPER_NOT_READY)
SENT: dict[str, Any] = {"outcome": "fired", "outputs": {"bluetooth": "ok"}}
PICTURES_ON = IntervalometerSettings(take_pictures=True)


def printing(layer: int | None, state: str = "printing") -> MoonrakerReading:
    return MoonrakerReading(PrintStatus(state, CUBE, layer, None if layer is None else 150))


def held(state: str, layer: int) -> MoonrakerReading:
    return MoonrakerReading(PrintStatus(state, CUBE, layer, 150))


class StandInBox:
    """Notes every shot asked for and answers each with the same report."""

    def __init__(self, answer: dict[str, Any] | None = None) -> None:
        self.answer = answer or SENT
        self.occasions: list[str] = []

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        self.occasions.append(occasion)
        return {**self.answer, "shot": len(self.occasions)}


def follower_over(
    readings: list[MoonrakerReading],
    box: StandInBox,
    settings: IntervalometerSettings = PICTURES_ON,
    record_file: Path | None = None,
    look_up_ending: EndingLookup = no_lookup,
) -> PrintFollower:
    supply: Iterator[MoonrakerReading] = iter(readings)
    wall = Clocks(wall=lambda: 1000.0)
    follower = PrintFollower(lambda: next(supply), box, lambda: settings, record_file, wall)
    follower.look_up_ending = look_up_ending
    return follower


def follow_all(
    readings: list[MoonrakerReading],
    box: StandInBox,
    settings: IntervalometerSettings = PICTURES_ON,
    record_file: Path | None = None,
    look_up_ending: EndingLookup = no_lookup,
) -> PrintFollower:
    follower = follower_over(readings, box, settings, record_file, look_up_ending)
    for _ in readings:
        follower.follow_once()
    return follower


def test_a_whole_print_is_shot_per_layer_and_once_more_at_the_end() -> None:
    box = StandInBox()
    readings = [
        STANDBY,
        printing(None),
        printing(0),
        printing(0),
        printing(1),
        printing(2),
        held("complete", 2),
        held("complete", 2),
        STANDBY,
    ]
    follower = follow_all(readings, box)
    assert box.occasions == [
        "layer 0 shot",
        "layer 1 shot",
        "layer 2 shot",
        "last shot (complete)",
    ]
    [followed] = follower.snapshot()["prints"]
    assert followed["asked"] == 4
    assert followed["confirmed"] == 4
    assert followed["missed"] == {}
    assert followed["ended"] == "complete"


def test_a_cancelled_print_gets_its_last_shot_too() -> None:
    box = StandInBox()
    follow_all([printing(0), printing(1), held("cancelled", 1)], box)
    assert box.occasions[-1] == "last shot (cancelled)"


def test_with_no_box_every_shot_is_asked_and_recorded_as_missed() -> None:
    box = StandInBox({"outcome": "no-box"})
    follower = follow_all([printing(0), printing(1)], box)
    [followed] = follower.snapshot()["prints"]
    assert followed["asked"] == 2
    assert followed["confirmed"] == 0
    assert followed["missed"] == {"no-box": 2}


def test_layers_a_poll_missed_are_recorded_and_not_shot() -> None:
    box = StandInBox()
    follower = follow_all([printing(4), printing(7)], box)
    assert box.occasions == ["layer 4 shot", "layer 7 shot"]
    assert follower.snapshot()["prints"][0]["missed"] == {"layer-unseen": 2}


def test_a_reading_without_a_status_neither_ends_the_print_nor_shoots() -> None:
    # Klipper restarting mid-print: Moonraker answers without print_stats for a while.
    box = StandInBox()
    follower = follow_all([printing(3), NOT_READY, NOT_READY, printing(4)], box)
    assert box.occasions == ["layer 3 shot", "layer 4 shot"]
    assert follower.snapshot()["prints"][0]["ended"] is None


def test_klipper_back_on_standby_ends_the_print_as_interrupted_with_a_last_shot() -> None:
    box = StandInBox()
    follow_all([printing(3), NOT_READY, STANDBY], box)
    assert box.occasions[-1] == "last shot (interrupted)"


def test_a_cancel_the_printer_did_not_hold_takes_its_ending_from_the_history() -> None:
    # The Ender 2 Pro, 2026-11-27: printing, then standby; the history said cancelled.
    asked: list[tuple[str, float]] = []

    def history(filename: str, seen_started_at: float) -> str | None:
        asked.append((filename, seen_started_at))
        return "cancelled"

    box = StandInBox()
    follower = follow_all([printing(3), STANDBY], box, look_up_ending=history)
    assert box.occasions[-1] == "last shot (cancelled)"
    assert follower.snapshot()["prints"][0]["ended"] == "cancelled"
    assert asked == [(CUBE, 1000.0)]


def test_an_ending_the_readings_saw_is_not_looked_up() -> None:
    asked: list[str] = []

    def history(filename: str, seen_started_at: float) -> str | None:
        asked.append(filename)
        return "cancelled"

    box = StandInBox()
    follow_all([printing(3), held("complete", 3)], box, look_up_ending=history)
    assert box.occasions[-1] == "last shot (complete)"
    assert asked == []


def test_a_paused_print_takes_no_shots_while_paused() -> None:
    box = StandInBox()
    follow_all([printing(5), printing(5, "paused"), printing(5, "paused"), printing(6)], box)
    assert box.occasions == ["layer 5 shot", "layer 6 shot"]


def test_polls_fast_while_following_and_slowly_otherwise() -> None:
    follower = follower_over([STANDBY, printing(0), held("complete", 0)], StandInBox())
    assert follower.follow_once() == IDLE_POLL_S
    assert follower.follow_once() == FOLLOWING_POLL_S
    assert follower.follow_once() == IDLE_POLL_S


def test_the_snapshot_says_how_the_printer_answered() -> None:
    unreachable = MoonrakerReading(None, UNREACHABLE, "connection refused")
    follower = follower_over([unreachable, printing(12)], StandInBox())
    assert follower.snapshot()["moonraker"] == NOT_ASKED_YET
    follower.follow_once()
    assert follower.snapshot() == {
        "moonraker": UNREACHABLE,
        "detail": "connection refused",
        "print": None,
        "video_plan": None,
        "prints": [],
        "record_problem": None,
        "parking": {
                "macro_installed": False,
                "macro_arms_itself": False,
                "armed_for_layer": None,
                "parks": 0,
                "problem": None,
                "can_go_straight_on": False,
                "way_back_held_because": None,
            },
        "builtin_timelapse": {
            "recording": None,
            "macro_takes_its_frames": False,
            "parks_for_it": False,
            "can_keep_frames_in_place": False,
        },
    }
    follower.follow_once()
    snapshot = follower.snapshot()
    assert snapshot["moonraker"] == "ok"
    assert snapshot["print"] == {
        "state": "printing",
        "filename": CUBE,
        "current_layer": 12,
        "total_layer": 150,
    }
    assert snapshot["prints"][0]["started_at"] == 1000.0
    assert snapshot["record_problem"] is None


def test_the_thread_stops_when_asked() -> None:
    box = StandInBox()
    follower = PrintFollower(lambda: STANDBY, box, lambda: PICTURES_ON)
    following = threading.Thread(target=follower.run, daemon=True)
    following.start()
    follower.stop()
    following.join(timeout=2.0)
    assert not following.is_alive()


def test_with_pictures_off_nothing_fires_and_the_due_shots_are_counted() -> None:
    box = StandInBox()
    off = IntervalometerSettings()
    follower = follow_all([printing(0), printing(1), printing(4), held("complete", 4)], box, off)
    assert box.occasions == []
    [followed] = follower.snapshot()["prints"]
    # Layers 0, 1 and 4 and the last frame were due; nothing was asked, nothing counts as missed.
    assert followed["pictures_off"] == 4
    assert followed["asked"] == 0
    assert followed["missed"] == {}


def test_switching_pictures_on_mid_print_shoots_from_the_next_layer() -> None:
    box = StandInBox()
    readings = [printing(0), printing(1), printing(2), printing(3)]
    supply: Iterator[MoonrakerReading] = iter(readings)
    current = [IntervalometerSettings()]
    follower = PrintFollower(lambda: next(supply), box, lambda: current[0])
    follower.follow_once()
    follower.follow_once()
    current[0] = PICTURES_ON
    follower.follow_once()
    follower.follow_once()
    assert box.occasions == ["layer 2 shot", "layer 3 shot"]


def test_every_n_layers_and_no_frame_at_print_end() -> None:
    box = StandInBox()
    settings = dataclasses.replace(PICTURES_ON, every_n_layers=2, frame_at_print_end=False)
    readings = [printing(layer) for layer in range(5)] + [held("complete", 4)]
    follow_all(readings, box, settings)
    assert box.occasions == ["layer 0 shot", "layer 2 shot", "layer 4 shot"]


def test_unseen_layers_count_only_the_frames_they_cost() -> None:
    box = StandInBox()
    settings = dataclasses.replace(PICTURES_ON, every_n_layers=5)
    follower = follow_all([printing(4), printing(11)], box, settings)
    # From 4 to 11 crosses the blocks starting at 5 and 10: one shot taken, one frame lost.
    assert box.occasions == ["layer 11 shot"]
    assert follower.snapshot()["prints"][0]["missed"] == {"layer-unseen": 1}


def test_the_record_is_written_as_it_goes_and_read_back_by_the_next_run(tmp_path: Path) -> None:
    record_file = tmp_path / "shots.json"
    whole_print = [printing(0), printing(1), held("complete", 1)]
    follow_all(whole_print, StandInBox(), PICTURES_ON, record_file)
    next_run = PrintFollower(lambda: STANDBY, StandInBox(), lambda: PICTURES_ON, record_file)
    [followed] = next_run.snapshot()["prints"]
    assert followed["asked"] == 3
    assert followed["ended"] == "complete"


class PretendMonotonic:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def time_mode_follower(
    readings: list[MoonrakerReading], box: StandInBox, settings: IntervalometerSettings
) -> tuple[PrintFollower, PretendMonotonic]:
    supply: Iterator[MoonrakerReading] = iter(readings)
    monotonic = PretendMonotonic()
    clocks = Clocks(wall=lambda: 1000.0, monotonic=monotonic)
    follower = PrintFollower(lambda: next(supply), box, lambda: settings, clocks=clocks)
    return follower, monotonic


def follow_one_a_second(follower: PrintFollower, monotonic: PretendMonotonic, rounds: int) -> None:
    for _ in range(rounds):
        follower.follow_once()
        monotonic.now += 1.0


BY_TIME_EVERY_5_S = dataclasses.replace(PICTURES_ON, shot_mode="time", print_interval_s=5.0)


def test_by_time_the_opening_frame_then_a_picture_every_interval_from_layer_1() -> None:
    box = StandInBox()
    readings = [printing(0)] * 3 + [printing(1)] * 12
    follower, monotonic = time_mode_follower(readings, box, BY_TIME_EVERY_5_S)
    follow_one_a_second(follower, monotonic, len(readings))
    assert box.occasions == ["start shot", "time shot (layer 1)", "time shot (layer 1)"]


def test_by_time_on_the_u1_the_bed_is_taken_once_not_at_the_start_and_again_at_layer_0() -> None:
    # The U1's order: the print starts with no layer, and layer 0 follows moments later.
    box = StandInBox()
    readings = [printing(None)] + [printing(0)] * 3 + [printing(1)] * 12
    follower, monotonic = time_mode_follower(readings, box, BY_TIME_EVERY_5_S)
    follow_one_a_second(follower, monotonic, len(readings))
    assert box.occasions == ["start shot", "time shot (layer 1)", "time shot (layer 1)"]


def test_by_time_a_pause_is_not_counted() -> None:
    box = StandInBox()
    readings = [printing(1)] * 3 + [printing(1, "paused")] * 30 + [printing(1)] * 3
    follower, monotonic = time_mode_follower(readings, box, BY_TIME_EVERY_5_S)
    follow_one_a_second(follower, monotonic, len(readings))
    # Picked up at layer 1: two seconds counted before the pause, none during it, three after.
    assert box.occasions == ["time shot (layer 1)"]


def test_by_time_with_no_layer_numbers_the_print_opens_with_a_frame_and_the_clock_runs() -> None:
    # The Ender 2 Pro, 2026-11-27: no layer numbers, and until 0.0.9 no picture of the bed.
    box = StandInBox()
    readings = [printing(None)] * 11
    follower, monotonic = time_mode_follower(readings, box, BY_TIME_EVERY_5_S)
    follow_one_a_second(follower, monotonic, len(readings))
    assert box.occasions == [
        "start shot",
        "time shot (layer None)",
        "time shot (layer None)",
    ]


def test_by_time_with_pictures_off_the_due_pictures_are_counted() -> None:
    box = StandInBox()
    off = dataclasses.replace(BY_TIME_EVERY_5_S, take_pictures=False)
    readings = [printing(0)] + [printing(1)] * 11
    follower, monotonic = time_mode_follower(readings, box, off)
    follow_one_a_second(follower, monotonic, len(readings))
    assert box.occasions == []
    assert follower.snapshot()["prints"][0]["pictures_off"] == 3
