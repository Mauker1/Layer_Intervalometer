# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""UniFi Protect as where the webcam's pictures come from (since 0.7.4, DESIGN.md 4.12).

His calls of 2026-12-15: the settings name the console, its camera and whether its own
certificate is accepted (`network_camera_kind` "protect"); the key is kept apart
(`network_camera_key.py`). Each shot asks once, for the best quality the camera gives: high
quality first, and when the console says the camera does not give a full HD snapshot, the normal
one, remembered for that camera until the service restarts so later shots ask for it straight
away. The page is told so (`small_only`) and says it, since the pictures are then 640 x 360.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

from layer_intervalometer.network_camera import ConsoleCamera
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.protect_snapshot import (
    FULL_HD_REFUSED,
    protect_cameras,
    protect_snapshot,
)
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.webcam_snapshot import SnapshotError

PROTECT_KIND = "protect"


def chosen_protect_camera(settings: IntervalometerSettings) -> ConsoleCamera | None:
    """The Protect camera the settings choose, or None when the pictures come from elsewhere."""
    if settings.network_camera_kind != PROTECT_KIND:
        return None
    return ConsoleCamera(
        settings.network_camera_address,
        settings.network_camera_id,
        settings.network_camera_own_certificate,
    )


class ProtectSource:
    """The camera chosen, the key, and which cameras gave only their small picture since the
    service started."""

    kind = PROTECT_KIND
    label = "UniFi Protect"

    def __init__(
        self, key: NetworkCameraKey, chosen: Callable[[], ConsoleCamera | None]
    ) -> None:
        self.key = key
        self.chosen = chosen
        self.lock = threading.Lock()
        self.small_only: set[str] = set()

    def picture(self, camera: ConsoleCamera) -> bytes | str:
        """The camera's picture, or the one word that says why there is none."""
        try:
            return self.best_picture(camera)
        except SnapshotError as failure:
            return failure.reason

    def best_picture(self, camera: ConsoleCamera) -> bytes:
        key = self.key.read()
        if self.gives_small_only(camera):
            return protect_snapshot(camera, key, high_quality=False)
        try:
            return protect_snapshot(camera, key, high_quality=True)
        except SnapshotError as failure:
            if failure.reason != FULL_HD_REFUSED:
                raise
        with self.lock:
            self.small_only.add(camera.camera_id)
        return protect_snapshot(camera, key, high_quality=False)

    def gives_small_only(self, camera: ConsoleCamera) -> bool:
        with self.lock:
            return camera.camera_id in self.small_only

    def cameras(self, address: str, own_certificate: bool) -> list[dict[str, str]]:
        """The console's cameras, asked with the saved key. SnapshotError with the reason."""
        return protect_cameras(address, self.key.read(), own_certificate)

    def report(self) -> dict[str, Any]:
        """What the page may know: whether Protect is chosen, whether a key is set (never the
        key), and whether the chosen camera gave only its small picture."""
        camera = self.chosen()
        small_only = camera is not None and self.gives_small_only(camera)
        return {
            "chosen": camera is not None,
            "key_set": self.key.is_set(),
            "small_only": small_only,
        }
