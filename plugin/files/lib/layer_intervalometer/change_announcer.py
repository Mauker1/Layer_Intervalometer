# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Telling Moonraker's clients that the summary changed (since 0.10.0).

On a thread of its own, which looks at the summary once a second and compares. The parts that take
pictures know nothing of it, so nothing here can hold a shot up, whatever Moonraker is doing.

What is sent is only that something changed: the clients then read the summary through our
component. Where Moonraker has no such component it answers 404, and this asks again once a minute
instead of looking every second for nobody.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from http import HTTPStatus
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request

from layer_intervalometer.moonraker import LOOPBACK

CHANGED_PATH = "/server/layer_intervalometer/changed"
ANNOUNCE_TIMEOUT_S = 3.0
LOOK_EVERY_S = 1.0
# After a Moonraker that did not take it: it is restarting, or it has no component.
AFTER_A_FAILURE_S = 5.0
WITHOUT_A_COMPONENT_S = 60.0

TOLD = "told"
NO_COMPONENT = "no-component"
NOT_TOLD = "not-told"

_log = logging.getLogger("bespok3d.layer_intervalometer")


def announce_change(base_url: str, timeout_s: float = ANNOUNCE_TIMEOUT_S) -> str:
    """Ask our component to tell its clients. Never raises."""
    request = Request(  # noqa: S310  loopback http, the base URL is ours
        f"{base_url.rstrip('/')}{CHANGED_PATH}",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with LOOPBACK.open(request, timeout=timeout_s):
            return TOLD
    except HTTPError as refusal:
        return NO_COMPONENT if refusal.code == HTTPStatus.NOT_FOUND else NOT_TOLD
    except OSError:
        return NOT_TOLD


class ChangeAnnouncer:
    """Announces every change of the summary, and one that did not get through again."""

    def __init__(self, summary: Callable[[], dict[str, Any]], announce: Callable[[], str]) -> None:
        self.summary = summary
        self.announce = announce
        self.stopping = threading.Event()
        # None until a first announcement got through, so a client that found the service missing
        # a moment ago is told that it is there.
        self.told_of: dict[str, Any] | None = None
        self.last_outcome = ""

    def look_once(self) -> float:
        """One look. Returns how long to wait before the next."""
        seen = self.summary()
        if seen == self.told_of:
            return LOOK_EVERY_S
        outcome = self.announce()
        self.note(outcome)
        if outcome == TOLD:
            self.told_of = seen
            return LOOK_EVERY_S
        return WITHOUT_A_COMPONENT_S if outcome == NO_COMPONENT else AFTER_A_FAILURE_S

    def note(self, outcome: str) -> None:
        """One line in the log when it starts or stops working, not one per change."""
        if outcome != self.last_outcome:
            _log.info("clients of Moonraker: %s", outcome)
        self.last_outcome = outcome

    def run(self) -> None:
        """Wait, then look, until stopped. The thread's target."""
        wait_s = LOOK_EVERY_S
        while not self.stopping.wait(wait_s):
            wait_s = self.look_once()

    def stop(self) -> None:
        self.stopping.set()
