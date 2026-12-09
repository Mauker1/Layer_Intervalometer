# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend camera with the companion's `Camera` shape, told what to do by each test."""

from __future__ import annotations

import time

from layer_intervalometer_usb.camera import CameraError


class PretendCamera:
    def __init__(self, trigger_takes_s: float = 0.0, trigger_fails_with: str | None = None) -> None:
        self.trigger_takes_s = trigger_takes_s
        self.trigger_fails_with = trigger_fails_with
        self.triggers = 0
        self.files_to_add: list[str] = []
        self.closed = False

    def trigger(self) -> str | None:
        time.sleep(self.trigger_takes_s)
        if self.trigger_fails_with is not None:
            raise CameraError(self.trigger_fails_with)
        self.triggers += 1
        return None

    def next_file_added(self, timeout_ms: int) -> str | None:
        if self.files_to_add:
            return self.files_to_add.pop(0)
        time.sleep(min(timeout_ms, 20) / 1000)
        return None

    def close(self) -> None:
        self.closed = True
