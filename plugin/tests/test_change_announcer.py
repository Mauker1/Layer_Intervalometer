# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saying that the summary changed: once per change, and again when it did not get through."""

from __future__ import annotations

from typing import Any

from layer_intervalometer.change_announcer import (
    AFTER_A_FAILURE_S,
    LOOK_EVERY_S,
    NO_COMPONENT,
    NOT_TOLD,
    TOLD,
    WITHOUT_A_COMPONENT_S,
    ChangeAnnouncer,
    announce_change,
)

NOBODY_LISTENS_HERE = "http://127.0.0.1:1"


class Listening:
    """A summary that can change, and a Moonraker that answers as it is told to."""

    def __init__(self) -> None:
        self.summary: dict[str, Any] = {"confirmed": 1}
        self.answer = TOLD
        self.told = 0
        self.announcer = ChangeAnnouncer(lambda: dict(self.summary), self.hear)

    def hear(self) -> str:
        self.told += 1
        return self.answer


def test_the_first_look_announces_and_the_next_has_nothing_to_say() -> None:
    listening = Listening()
    waits = [listening.announcer.look_once() for _look in range(3)]
    assert listening.told == 1
    assert waits == [LOOK_EVERY_S] * 3


def test_every_change_is_announced_once() -> None:
    listening = Listening()
    listening.announcer.look_once()
    listening.summary["confirmed"] = 2
    listening.announcer.look_once()
    listening.announcer.look_once()
    assert listening.told == 2


def test_a_change_that_did_not_get_through_is_announced_again() -> None:
    listening = Listening()
    listening.answer = NOT_TOLD
    assert listening.announcer.look_once() == AFTER_A_FAILURE_S
    listening.answer = TOLD
    listening.announcer.look_once()
    listening.announcer.look_once()
    assert listening.told == 2


def test_without_the_component_it_looks_rarely() -> None:
    listening = Listening()
    listening.answer = NO_COMPONENT
    assert listening.announcer.look_once() == WITHOUT_A_COMPONENT_S


def test_a_moonraker_that_is_not_there_is_an_answer() -> None:
    assert announce_change(NOBODY_LISTENS_HERE, 0.5) == NOT_TOLD
