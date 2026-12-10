# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The minimum gap: never fire twice within it, whatever asked for the shot.

Your call on 2026-11-25: **a shot due inside the gap waits for the gap to pass, then fires.** No
frame is lost; the picture is up to the gap late. It sits in front of the box for every shot, a
layer's, the print's last frame and the page's test shot alike, because the gap is for the
camera (one that needs time to write) and the camera cannot tell who asked.

Shots go through one at a time under a lock, so a test shot pressed during a print waits its turn
and keeps the gap too. Only a shot the box was actually sent counts as the last one fired: with
no box found nothing was fired, and the next shot need not wait for it.

The wait holds the print follower's thread, so while it waits no layer is read. A gap longer
than a layer takes loses frames, and the shot record says so (`layer-unseen`).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

from layer_intervalometer.box_shot import SHOT_FIRED

TEST_SHOT = "test shot"


class Box(Protocol):
    """Whatever fires the camera and reports on the box: the box watch, or a test's stand-in."""

    def snapshot(self) -> dict[str, Any]: ...

    def fire_shot(self, occasion: str) -> dict[str, Any]: ...

    def forget_phones(self) -> dict[str, Any]: ...

    def ask_faults_now(self) -> dict[str, Any]: ...

    def fault_history(self) -> dict[str, Any]: ...

    def fetch_picture(self) -> dict[str, Any]: ...


class ShotSpacer:
    """The box, with the minimum gap kept between any two shots it is sent."""

    def __init__(
        self,
        box: Box,
        minimum_gap_s: Callable[[], float],
        monotonic: Callable[[], float] = time.monotonic,
        wait: Callable[[float], None] = time.sleep,
    ) -> None:
        self.box = box
        self.minimum_gap_s = minimum_gap_s
        self.monotonic = monotonic
        self.wait = wait
        self.lock = threading.Lock()
        self.last_fired_at: float | None = None

    def snapshot(self) -> dict[str, Any]:
        return self.box.snapshot()

    def fire_test_shot(self) -> dict[str, Any]:
        """The page's button: fire once, as soon as the gap allows."""
        return self.fire_shot(TEST_SHOT)

    def forget_phones(self) -> dict[str, Any]:
        """Fires nothing, so the gap has nothing to say about it."""
        return self.box.forget_phones()

    def ask_faults_now(self) -> dict[str, Any]:
        """Fires nothing either (since 0.0.27)."""
        return self.box.ask_faults_now()

    def fault_history(self) -> dict[str, Any]:
        return self.box.fault_history()

    def fetch_picture(self) -> dict[str, Any]:
        """Fires nothing (since 0.5.0)."""
        return self.box.fetch_picture()

    def fire_shot(self, occasion: str) -> dict[str, Any]:
        """Wait out what is left of the gap, if anything, then ask the box to fire."""
        with self.lock:
            held_s = self.time_left_in_gap()
            if held_s > 0:
                self.wait(held_s)
            fired_at = self.monotonic()
            report = self.box.fire_shot(occasion)
            if report.get("outcome") == SHOT_FIRED:
                self.last_fired_at = fired_at
        if held_s > 0:
            report = {**report, "held_s": round(held_s, 2)}
        return report

    def time_left_in_gap(self) -> float:
        if self.last_fired_at is None:
            return 0.0
        since_last = self.monotonic() - self.last_fired_at
        return max(0.0, self.minimum_gap_s() - since_last)
