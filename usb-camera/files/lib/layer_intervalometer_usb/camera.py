# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the companion needs from a camera, whatever speaks to it.

`gphoto_camera.py` is the real one; the tests use a pretend one. Keeping the shape this small is
what lets everything above it be tested on a machine with no camera and no gphoto2.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol


class CameraError(Exception):
    """A camera that failed. `reason` is one word, as it goes into a `fired` line."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Camera(Protocol):
    """One open camera. `chdk` says it speaks through libgphoto2's CHDK driver (since 0.4.2)."""

    chdk: bool

    def trigger(self) -> str | None:
        """Return the saved path for synchronous capture, or None for an accepted trigger."""

    def still_there(self) -> bool:
        """Whether the camera is still on the USB port it was opened on. Never talks to it."""

    def next_file_added(self, timeout_ms: int) -> str | None:
        """Wait up to `timeout_ms` for an event; the new file's path if it was one, else None."""

    def fetch(self, camera_path: str, whole: bool) -> bytes:
        """A file off the card: the whole of it, or the thumbnail the camera keeps in it."""

    def close(self) -> None:
        """Let the camera go. Never raises."""


# Opens the camera to use, or returns None when there is none. Raises CameraError.
OpenCamera = Callable[[], Camera | None]
