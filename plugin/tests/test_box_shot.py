# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Asking a box to fire, over a real port to a pretend box."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from box_on_a_pty import BoxOnAPty
from layer_intervalometer import box_shot
from layer_intervalometer.box_shot import (
    SHOT_FIRED,
    SHOT_NOT_ANSWERED,
    ShotResult,
    fire,
    fire_line,
    output_results_in,
)
from layer_intervalometer.serial_line import SerialLine
from layer_intervalometer.socket_line import SocketLine

QUICK_REPLY_TIMEOUT_S = 0.3


def shot_from(
    answer_for: Callable[[str], str | None], shot_number: int = 1
) -> tuple[ShotResult, list[str]]:
    """Fire once at a pretend box answering with `answer_for`; the result and what the box heard."""
    box = BoxOnAPty(answer_for)
    line = SerialLine(box.port_path)
    try:
        return fire(line, shot_number, reply_timeout_s=QUICK_REPLY_TIMEOUT_S), box.heard
    finally:
        line.close()
        box.close()


def test_a_fired_answer_names_each_output() -> None:
    assert output_results_in("fired 7 bluetooth=ok cable=no-camera", 7) == {
        "bluetooth": "ok",
        "cable": "no-camera",
    }


@pytest.mark.parametrize(
    "answer",
    ["", "unknown", "fired", "fired 8 bluetooth=ok", "fired 7 bluetooth", "fire 7", "fired seven"],
)
def test_anything_else_is_not_the_answer_to_shot_7(answer: str) -> None:
    assert output_results_in(answer, 7) is None


def test_the_box_is_sent_one_fire_line_with_the_shot_number() -> None:
    shot, heard = shot_from(lambda request_line: "fired 3 bluetooth=ok", shot_number=3)
    assert shot == ShotResult(SHOT_FIRED, 3, {"bluetooth": "ok"})
    assert heard == ["fire 3"]


def test_a_reason_for_not_sending_comes_through_as_the_box_gave_it() -> None:
    shot, _ = shot_from(lambda request_line: "fired 1 bluetooth=no-phone")
    assert shot.outcome == SHOT_FIRED
    assert shot.output_results == {"bluetooth": "no-phone"}


def test_a_late_answer_to_an_older_shot_is_never_taken_for_this_one() -> None:
    shot, _ = shot_from(lambda request_line: "fired 4 bluetooth=ok\r\nfired 5 bluetooth=ok", 5)
    assert shot == ShotResult(SHOT_FIRED, 5, {"bluetooth": "ok"})


def test_only_a_late_answer_is_no_answer_and_is_not_quoted_as_unexpected() -> None:
    shot, _ = shot_from(lambda request_line: "fired 4 bluetooth=ok", 5)
    assert shot == ShotResult(SHOT_NOT_ANSWERED, 5)


def test_a_silent_box_is_no_answer() -> None:
    shot, heard = shot_from(lambda request_line: None)
    assert shot.outcome == SHOT_NOT_ANSWERED
    assert heard == ["fire 1"]


def test_something_else_is_no_answer_and_says_what_came() -> None:
    # The S3 with the box program stopped: its prompt answers a `fire` line with an error.
    shot, _ = shot_from(lambda request_line: "SyntaxError: invalid syntax")
    assert shot.outcome == SHOT_NOT_ANSWERED
    assert shot.unexpected_lines == ("SyntaxError: invalid syntax",)


class PortThatFails(SerialLine):
    """A port that is open as far as the caller knows, and refuses the line."""

    def __init__(self) -> None:
        self.port_path = "/dev/pretend-port-that-fails"
        self.received = b""

    def discard_input(self) -> None:
        return None

    def write_line(self, text: str) -> None:
        raise OSError(f"{self.port_path} took nothing")


def test_a_port_that_fails_is_no_answer_and_never_an_exception() -> None:
    shot = fire(PortThatFails(), 1, reply_timeout_s=QUICK_REPLY_TIMEOUT_S)
    assert shot.outcome == SHOT_NOT_ANSWERED
    assert shot.unexpected_lines == ("/dev/pretend-port-that-fails took nothing",)


def test_an_answer_that_arrives_in_pieces_is_the_answer() -> None:
    # On the Mac with the S3 on 2026-11-18 the phone took the picture and the page said the box
    # did not answer: the first read held part of the line, and the rest was never waited for.
    box = BoxOnAPty(in_pieces=True)
    line = SerialLine(box.port_path)
    try:
        shot = fire(line, 1, reply_timeout_s=2.0)
    finally:
        line.close()
        box.close()
    assert shot == ShotResult(SHOT_FIRED, 1, {"bluetooth": "ok"})


def test_a_choice_goes_on_the_fire_line_in_its_order() -> None:
    # 0.0.20, to a box on firmware 0.5.0 or later (`output_choice.py`).
    box = BoxOnAPty(lambda request_line: "fired 4 cable=ok infrared:canon=ok")
    line = SerialLine(box.port_path)
    try:
        shot = fire(line, 4, ["cable", "infrared:canon"], reply_timeout_s=QUICK_REPLY_TIMEOUT_S)
    finally:
        line.close()
        box.close()
    assert shot == ShotResult(SHOT_FIRED, 4, {"cable": "ok", "infrared:canon": "ok"})
    assert box.heard == ["fire 4 cable,infrared:canon"]


def test_no_choice_is_fire_and_the_number_alone() -> None:
    assert fire_line(5, None) == "fire 5"
    assert fire_line(5, ["bluetooth"]) == "fire 5 bluetooth"


def test_the_usb_camera_companion_is_given_longer_to_answer_than_a_box() -> None:
    # Through CHDK the companion answers once the picture is saved: up to about 6 s (0.3.4).
    companion_line = SocketLine.__new__(SocketLine)
    serial_line = SerialLine.__new__(SerialLine)
    assert box_shot.reply_timeout_for(companion_line) == box_shot.COMPANION_FIRE_REPLY_TIMEOUT_S
    assert box_shot.reply_timeout_for(serial_line) == box_shot.FIRE_REPLY_TIMEOUT_S
    assert box_shot.COMPANION_FIRE_REPLY_TIMEOUT_S > 8.0
