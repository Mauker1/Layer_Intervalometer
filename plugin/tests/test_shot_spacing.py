# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The minimum gap: a shot inside it waits for the rest of it, then fires. On a pretend clock."""

from __future__ import annotations

from typing import Any

from layer_intervalometer.shot_spacing import TEST_SHOT, ShotSpacer


class PretendClock:
    """A monotonic clock that only moves when told to, or when something waits on it."""

    def __init__(self) -> None:
        self.now = 100.0
        self.waits: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


class StandInBox:
    def __init__(self, outcome: str = "fired") -> None:
        self.forgets_asked = 0
        self.outcome = outcome
        self.occasions: list[str] = []

    def snapshot(self) -> dict[str, Any]:
        return {"box": {"state": "found"}}

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        self.occasions.append(occasion)
        return {"outcome": self.outcome, "shot": len(self.occasions)}

    def forget_phones(self) -> dict[str, Any]:
        self.forgets_asked += 1
        return {"outcome": "forgotten"}

    def ask_faults_now(self) -> dict[str, Any]:
        return {"outcome": "asked", "faults": []}

    def fault_history(self) -> dict[str, Any]:
        return {"faults": [], "kept_in_file": False, "problem": None}

    def fetch_picture(self) -> dict[str, Any]:
        return {"outcome": "saved"}


def spacer_over(box: StandInBox, clock: PretendClock, gap_s: float = 2.0) -> ShotSpacer:
    return ShotSpacer(box, lambda: gap_s, monotonic=clock.monotonic, wait=clock.wait)


def test_the_first_shot_fires_at_once() -> None:
    clock = PretendClock()
    box = StandInBox()
    report = spacer_over(box, clock).fire_shot("layer 0 shot")
    assert clock.waits == []
    assert box.occasions == ["layer 0 shot"]
    assert "held_s" not in report


def test_a_shot_inside_the_gap_waits_for_the_rest_of_it_then_fires() -> None:
    clock = PretendClock()
    box = StandInBox()
    spacer = spacer_over(box, clock)
    spacer.fire_shot("layer 0 shot")
    clock.now += 0.5
    report = spacer.fire_shot("layer 1 shot")
    assert clock.waits == [1.5]
    assert box.occasions == ["layer 0 shot", "layer 1 shot"]
    assert report["held_s"] == 1.5


def test_a_shot_after_the_gap_does_not_wait() -> None:
    clock = PretendClock()
    spacer = spacer_over(StandInBox(), clock)
    spacer.fire_shot("layer 0 shot")
    clock.now += 2.5
    spacer.fire_shot("layer 1 shot")
    assert clock.waits == []


def test_a_test_shot_keeps_the_gap_too() -> None:
    clock = PretendClock()
    box = StandInBox()
    spacer = spacer_over(box, clock)
    spacer.fire_shot("layer 3 shot")
    spacer.fire_test_shot()
    assert clock.waits == [2.0]
    assert box.occasions[-1] == TEST_SHOT


def test_a_shot_with_no_box_fired_nothing_so_the_next_need_not_wait() -> None:
    clock = PretendClock()
    box = StandInBox("no-box")
    spacer = spacer_over(box, clock)
    spacer.fire_shot("layer 0 shot")
    spacer.fire_shot("layer 1 shot")
    assert clock.waits == []


def test_a_gap_of_zero_never_waits() -> None:
    clock = PretendClock()
    spacer = spacer_over(StandInBox(), clock, gap_s=0.0)
    spacer.fire_shot("layer 0 shot")
    spacer.fire_shot("layer 1 shot")
    assert clock.waits == []


def test_the_gap_is_read_at_each_shot_so_a_change_applies_at_once() -> None:
    clock = PretendClock()
    gap = [2.0]
    spacer = ShotSpacer(StandInBox(), lambda: gap[0], monotonic=clock.monotonic, wait=clock.wait)
    spacer.fire_shot("layer 0 shot")
    gap[0] = 5.0
    spacer.fire_shot("layer 1 shot")
    assert clock.waits == [5.0]


def test_the_box_is_reported_as_it_is() -> None:
    assert spacer_over(StandInBox(), PretendClock()).snapshot() == {"box": {"state": "found"}}


def test_forgetting_phones_goes_straight_to_the_box_and_keeps_no_gap() -> None:
    clock = PretendClock()
    box = StandInBox()
    spacer = spacer_over(box, clock)
    spacer.fire_test_shot()
    assert spacer.forget_phones() == {"outcome": "forgotten"}
    assert box.forgets_asked == 1
    assert clock.waits == []


def test_asking_for_faults_goes_straight_to_the_box_and_keeps_no_gap() -> None:
    clock = PretendClock()
    spacer = spacer_over(StandInBox(), clock)
    spacer.fire_test_shot()
    assert spacer.ask_faults_now() == {"outcome": "asked", "faults": []}
    assert spacer.fault_history()["faults"] == []
    assert clock.waits == []
