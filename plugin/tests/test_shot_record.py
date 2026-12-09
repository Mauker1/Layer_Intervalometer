# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The shot record, fed events and shot reports by hand."""

from __future__ import annotations

from typing import Any

from layer_intervalometer.print_tracker import LayerReached, PrintEnded, PrintStarted
from layer_intervalometer.shot_policy import LAST_SHOT, LAYER_SHOT, DueShot
from layer_intervalometer.shot_record import LAYER_UNSEEN, ShotRecord, missed_reason

CUBE = "example-cube.gcode"
SENT: dict[str, Any] = {"outcome": "fired", "shot": 1, "outputs": {"bluetooth": "ok"}}
NO_PHONE: dict[str, Any] = {"outcome": "fired", "shot": 2, "outputs": {"bluetooth": "no-phone"}}


def layer_shot(layer: int) -> DueShot:
    return DueShot(LAYER_SHOT, layer=layer)


def test_a_shot_with_an_output_ok_is_confirmed() -> None:
    assert missed_reason(SENT) is None


def test_one_output_ok_is_enough_to_confirm() -> None:
    both = {"outcome": "fired", "outputs": {"bluetooth": "no-phone", "cable": "ok"}}
    assert missed_reason(both) is None


def test_a_shot_no_output_sent_is_missed_with_each_outputs_reason() -> None:
    assert missed_reason(NO_PHONE) == "bluetooth=no-phone"


def test_a_shot_the_box_did_not_fire_is_missed_with_the_outcome() -> None:
    assert missed_reason({"outcome": "no-box"}) == "no-box"
    assert missed_reason({"outcome": "no-answer", "shot": 3}) == "no-answer"


def test_a_box_that_lists_no_output_confirms_nothing() -> None:
    assert missed_reason({"outcome": "fired", "shot": 4}) == "no-output"


def test_a_whole_print_is_counted() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1000.0)
    record.event_seen(LayerReached(0), 1001.0)
    record.shot_taken(layer_shot(0), SENT)
    record.event_seen(LayerReached(3, layers_unseen=2), 1002.0)
    record.frames_unseen(2)
    record.shot_taken(layer_shot(3), NO_PHONE)
    record.event_seen(PrintEnded("complete"), 1003.0)
    record.shot_taken(DueShot(LAST_SHOT, ending="complete"), SENT)

    [followed] = record.as_report()
    assert followed["filename"] == CUBE
    assert followed["started_at"] == 1000.0
    assert followed["ended"] == "complete"
    assert followed["asked"] == 3
    assert followed["confirmed"] == 2
    # The unseen layers were never asked for, and still count as missed.
    assert followed["missed"] == {LAYER_UNSEEN: 2, "bluetooth=no-phone": 1}
    assert followed["pictures_off"] == 0
    assert followed["last_shot"] == {
        "occasion": LAST_SHOT,
        "layer": None,
        "ending": "complete",
        "shot": 1,
        "missed": None,
    }


def test_the_newest_print_comes_first_and_only_the_last_few_are_kept() -> None:
    record = ShotRecord(prints_kept=2)
    for number in range(3):
        record.event_seen(PrintStarted(f"example-{number}.gcode"), float(number))
    assert [followed["filename"] for followed in record.as_report()] == [
        "example-2.gcode",
        "example-1.gcode",
    ]


def test_events_with_no_print_started_change_nothing() -> None:
    record = ShotRecord()
    record.event_seen(LayerReached(5, layers_unseen=4), 1.0)
    record.frames_unseen(4)
    record.skipped_while_off()
    record.event_seen(PrintEnded("complete"), 2.0)
    record.shot_taken(layer_shot(5), SENT)
    assert record.as_report() == []


def test_the_report_is_a_copy_the_page_cannot_change() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1.0)
    record.shot_taken(layer_shot(0), NO_PHONE)
    report = record.as_report()
    report[0]["missed"]["bluetooth=no-phone"] = 99
    assert record.as_report()[0]["missed"] == {"bluetooth=no-phone": 1}


def test_shots_due_while_pictures_are_off_are_counted_apart_from_missed() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1.0)
    record.skipped_while_off()
    record.skipped_while_off()
    [followed] = record.as_report()
    assert followed["pictures_off"] == 2
    assert followed["asked"] == 0
    assert followed["missed"] == {}


def test_no_unseen_frames_add_nothing() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1.0)
    record.frames_unseen(0)
    assert record.as_report()[0]["missed"] == {}


# Since 0.4.0, each output's own count (his calls of 2026-12-09): a box and a camera on USB fired
# for the same shot are two cameras, and a miss of one must show though the shot was sent.
BOX_AND_CAMERA_SENT: dict[str, Any] = {
    "outcome": "fired", "shot": 5, "outputs": {"servo": "ok", "usb": "ok"}
}
CAMERA_SLOW: dict[str, Any] = {
    "outcome": "fired", "shot": 6, "outputs": {"servo": "ok", "usb": "slow"}
}
BOTH_MISSED: dict[str, Any] = {
    "outcome": "fired", "shot": 7, "outputs": {"servo": "no-answer", "usb": "slow"}
}


def test_each_output_is_counted_and_a_miss_of_one_output_is_kept_with_its_reason() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1000.0)
    for report in (BOX_AND_CAMERA_SENT, CAMERA_SLOW, BOTH_MISSED):
        record.shot_taken(layer_shot(0), report)
    printed = record.as_report()[0]
    assert (printed["asked"], printed["confirmed"]) == (3, 2)
    assert printed["missed"] == {"servo=no-answer usb=slow": 1}
    assert printed["by_output"] == {
        "servo": {"asked": 3, "sent": 2},
        "usb": {"asked": 3, "sent": 1},
    }
    # Only the shot that was sent all the same counts as a miss of one output.
    assert printed["partly_missed"] == {"usb=slow": 1}


def test_a_shot_with_no_outputs_counts_no_output() -> None:
    record = ShotRecord()
    record.event_seen(PrintStarted(CUBE), 1000.0)
    record.shot_taken(layer_shot(0), {"outcome": "no-box"})
    printed = record.as_report()[0]
    assert printed["by_output"] == {}
    assert printed["partly_missed"] == {}
