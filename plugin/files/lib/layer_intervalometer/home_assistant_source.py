# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Home Assistant as where the webcam's pictures come from (since 0.8.0, DESIGN.md 4.12).

His calls of 2026-12-14 and 17: any camera Home Assistant knows can take the pictures, Home
Assistant doing the video decoding rather than the printer. The settings name Home Assistant's
address, the camera entity and whether its own certificate is accepted (`network_camera_kind`
"home_assistant"), as they do a Protect console; the long-lived access token is kept apart
(`network_camera_key.py`), in a file of its own beside Protect's key. Each shot asks once.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from layer_intervalometer.home_assistant_snapshot import (
    home_assistant_cameras,
    home_assistant_snapshot,
)
from layer_intervalometer.network_camera import ConsoleCamera
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.webcam_snapshot import SnapshotError

HOME_ASSISTANT_KIND = "home_assistant"
# The token's file, beside the Protect key's file the service is given.
TOKEN_FILE_NAME = "home-assistant-token"


def chosen_home_assistant_camera(settings: IntervalometerSettings) -> ConsoleCamera | None:
    """The camera entity the settings choose, or None when the pictures come from elsewhere."""
    if settings.network_camera_kind != HOME_ASSISTANT_KIND:
        return None
    return ConsoleCamera(
        settings.network_camera_address,
        settings.network_camera_id,
        settings.network_camera_own_certificate,
    )


class HomeAssistantSource:
    """The camera entity chosen and the token."""

    kind = HOME_ASSISTANT_KIND
    label = "Home Assistant"

    def __init__(
        self, key: NetworkCameraKey, chosen: Callable[[], ConsoleCamera | None]
    ) -> None:
        self.key = key
        self.chosen = chosen

    def picture(self, camera: ConsoleCamera) -> bytes | str:
        """The entity's picture, or the one word that says why there is none."""
        try:
            return home_assistant_snapshot(camera, self.key.read())
        except SnapshotError as failure:
            return failure.reason

    def cameras(self, address: str, own_certificate: bool) -> list[dict[str, str]]:
        """Home Assistant's camera entities, asked with the saved token."""
        return home_assistant_cameras(address, self.key.read(), own_certificate)

    def report(self) -> dict[str, Any]:
        """Whether Home Assistant is chosen and whether a token is set, never the token."""
        chosen = self.chosen() is not None
        return {"chosen": chosen, "key_set": self.key.is_set(), "small_only": False}
