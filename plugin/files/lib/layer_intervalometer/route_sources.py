# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the routes read and act through, as protocols: the real parts, or a test's stand-ins."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from layer_intervalometer.home_assistant_source import HomeAssistantSource
from layer_intervalometer.moonraker import DEFAULT_MOONRAKER_URL
from layer_intervalometer.protect_source import ProtectSource
from layer_intervalometer.webcam_pictures import WebcamPictures


class BoxSource(Protocol):
    """Whatever knows the box: the shot spacing in front of the box watch, or a test's stand-in."""

    def snapshot(self) -> dict[str, Any]: ...

    def fire_test_shot(self) -> dict[str, Any]: ...

    def forget_phones(self) -> dict[str, Any]: ...

    def ask_faults_now(self) -> dict[str, Any]: ...

    def fault_history(self) -> dict[str, Any]: ...

    def fetch_picture(self) -> dict[str, Any]: ...


class PrintSource(Protocol):
    """Whatever follows the print: the print follower, or a test's stand-in."""

    def snapshot(self) -> dict[str, Any]: ...


class SettingsSource(Protocol):
    """Whatever keeps the settings: the settings store, or a test's stand-in."""

    def report(self) -> dict[str, Any]: ...

    def change(self, posted: dict[str, Any]) -> object: ...


class TimerSource(Protocol):
    """Whatever runs the free-running timer: the timer, or a test's stand-in."""

    def snapshot(self) -> dict[str, Any]: ...

    def start(self) -> dict[str, Any]: ...

    def stop(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class RouteSources:
    """Everything the routes read and act through, handed to the server as one."""

    box: BoxSource
    prints: PrintSource
    settings: SettingsSource
    timer: TimerSource
    # The webcam's pictures kept on the printer, and where Moonraker answers for its webcam list
    # (0.7.0); none in the tests that do not ask for them.
    webcam_pictures: WebcamPictures | None = None
    moonraker_url: str = DEFAULT_MOONRAKER_URL
    # The console's key and its cameras (0.8.0); none in the tests that do not ask for them.
    protect: ProtectSource | None = None
    # Home Assistant's token and its cameras (0.8.0); none in the tests that do not ask for them.
    home_assistant: HomeAssistantSource | None = None
