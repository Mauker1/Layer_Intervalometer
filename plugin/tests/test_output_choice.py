# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which outputs a shot fires, from the found box and the settings (0.0.20, his calls of
2026-12-02)."""

from __future__ import annotations

from typing import Any

import pytest
from layer_intervalometer.output_choice import (
    chosen_for,
    outputs_to_fire,
    takes_output_lists,
    webcam_is_chosen,
)

CARRIER_OUTPUTS = ["bluetooth", "cable", "infrared:nikon", "infrared:canon"]


def found_box(firmware: str, board: str = "xiao-c3-carrier") -> dict[str, Any]:
    return {"state": "found", "firmware": firmware, "board": board, "outputs": CARRIER_OUTPUTS}


def test_with_nothing_switched_off_every_output_fires_in_the_boxs_order() -> None:
    assert outputs_to_fire(CARRIER_OUTPUTS, (), ("nikon", "canon")) == CARRIER_OUTPUTS


def test_the_codes_go_in_the_order_chosen_where_the_light_stands() -> None:
    # The cable before the light (check 13); the codes in the order he set.
    assert outputs_to_fire(CARRIER_OUTPUTS, (), ("canon", "nikon")) == [
        "bluetooth",
        "cable",
        "infrared:canon",
        "infrared:nikon",
    ]


def test_a_code_not_chosen_is_not_sent() -> None:
    only_canon = outputs_to_fire(CARRIER_OUTPUTS, (), ("canon",))
    assert only_canon == ["bluetooth", "cable", "infrared:canon"]
    assert outputs_to_fire(CARRIER_OUTPUTS, (), ()) == ["bluetooth", "cable"]


def test_a_kind_switched_off_is_left_out_whole() -> None:
    assert outputs_to_fire(CARRIER_OUTPUTS, ("bluetooth", "infrared"), ("nikon",)) == ["cable"]


def test_every_kind_switched_off_leaves_nothing_to_fire() -> None:
    assert outputs_to_fire(CARRIER_OUTPUTS, ("bluetooth", "cable", "infrared"), ("nikon",)) == []


def test_a_code_the_box_does_not_list_is_left_out() -> None:
    assert outputs_to_fire(["bluetooth", "infrared:nikon"], (), ("canon", "nikon")) == [
        "bluetooth",
        "infrared:nikon",
    ]


@pytest.mark.parametrize(
    ("firmware", "board", "takes"),
    [
        ("0.5.0", "xiao-c3-carrier", True),
        ("0.5.12", "xiao-c3", True),
        ("1.0.0", "esp32-s3", True),
        ("0.4.2", "xiao-c3-carrier", False),
        ("0.4.10", "xiao-c3", False),
        ("0.5.0", "usb-camera", False),
        ("0.5.0-dev", "xiao-c3", False),
        ("", "xiao-c3", False),
    ],
)
def test_only_a_box_on_0_5_0_or_later_takes_a_list(firmware: str, board: str, takes: bool) -> None:
    assert takes_output_lists(found_box(firmware, board)) is takes


def test_an_older_box_and_the_companion_get_fire_with_no_list() -> None:
    # They fire everything they have, whatever was chosen; the page says so.
    assert chosen_for(found_box("0.4.2"), ("bluetooth",), ("canon",)) is None
    assert chosen_for(found_box("0.0.2", "usb-camera"), ("bluetooth",), ("canon",)) is None


def test_a_box_on_0_5_0_gets_the_choice() -> None:
    assert chosen_for(found_box("0.5.0"), ("bluetooth",), ("canon", "nikon")) == [
        "cable",
        "infrared:canon",
        "infrared:nikon",
    ]


def test_a_box_with_every_code_gets_them_in_the_order_chosen() -> None:
    # Pentax and Sony since box firmware 0.5.0 too (his call, 2026-12-02).
    every = [*CARRIER_OUTPUTS, "infrared:pentax", "infrared:sony"]
    assert outputs_to_fire(every, ("bluetooth", "cable"), ("sony", "nikon", "pentax")) == [
        "infrared:sony",
        "infrared:nikon",
        "infrared:pentax",
    ]


BOX_WITH_A_SERVO = ["bluetooth", "cable", "servo", "infrared:nikon"]


def test_the_servo_does_not_fire_until_switched_on() -> None:
    # His call, 2026-12-03: a box cannot tell whether a servo is plugged in (0.0.26).
    assert outputs_to_fire(BOX_WITH_A_SERVO, (), ("nikon",)) == [
        "bluetooth",
        "cable",
        "infrared:nikon",
    ]


def test_the_servo_fires_in_the_boxs_place_once_switched_on() -> None:
    assert outputs_to_fire(BOX_WITH_A_SERVO, ("bluetooth",), ("nikon",), ("servo",)) == [
        "cable",
        "servo",
        "infrared:nikon",
    ]


def test_a_box_on_0_6_0_gets_the_servo_only_when_it_is_on() -> None:
    box: dict[str, Any] = {"state": "found", "firmware": "0.6.0", "board": "xiao-c3-carrier"}
    box["outputs"] = BOX_WITH_A_SERVO
    assert chosen_for(box, (), ("nikon",)) == ["bluetooth", "cable", "infrared:nikon"]
    assert chosen_for(box, (), ("nikon",), ("servo",)) == BOX_WITH_A_SERVO


def test_the_camera_on_usb_fires_unless_usb_is_switched_off() -> None:
    # 0.4.0: the companion fires beside a box; `usb` in `outputs_off` leaves it out.
    companion = {"state": "found", "board": "usb-camera", "outputs": ["usb"]}
    assert chosen_for(companion, (), ()) is None
    assert chosen_for(companion, ("usb",), ()) == []


def test_the_webcam_takes_pictures_only_once_ticked() -> None:
    # 0.7.0: it writes to the printer's disk, so it is off until ticked, as the servo is.
    assert not webcam_is_chosen((), ())
    assert webcam_is_chosen((), ("webcam",))
    assert not webcam_is_chosen(("webcam",), ("webcam",))
