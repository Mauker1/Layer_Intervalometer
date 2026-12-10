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
        self.on_its_port = True
        self.used_after_it_left = False
        self.fetched: list[tuple[str, bool]] = []

    def still_there(self) -> bool:
        return self.on_its_port

    def trigger(self) -> str | None:
        if not self.on_its_port:
            self.used_after_it_left = True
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

    def fetch(self, camera_path: str, whole: bool) -> bytes:
        kind = b"whole" if whole else b"thumbnail"
        self.fetched.append((camera_path, whole))
        return b"\xff\xd8" + kind + b" of " + camera_path.encode()

    def close(self) -> None:
        if not self.on_its_port:
            self.used_after_it_left = True
        self.closed = True
