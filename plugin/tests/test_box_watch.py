# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The box watch, over a by-id directory whose entries point at pretend devices."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from box_on_a_pty import BoxOnAPty
from layer_intervalometer import box_finder, box_protocol, box_shot, box_watch
from layer_intervalometer.box_watch import BoxWatch

MICROPYTHON_BOARD = "usb-MicroPython_Board_in_FS_mode_00000000000000AA-if00"
TOOLHEAD = "usb-Klipper_stm32f105xc_0000000000000000000000AA-if00"


@pytest.fixture(autouse=True)
def quick_greetings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(box_protocol, "REPLY_TIMEOUT_S", 0.3)
    monkeypatch.setattr(box_protocol, "OPEN_SETTLE_S", 0.0)
    monkeypatch.setattr(box_protocol, "HELLO_ATTEMPTS", 2)
    monkeypatch.setattr(
        box_finder,
        "greet",
        lambda line: box_protocol.greet(line, reply_timeout_s=0.3, attempts=2, settle_s=0.0),
    )
    monkeypatch.setattr(
        box_watch,
        "fire",
        lambda line, shot_number, chosen=None: box_shot.fire(
            line, shot_number, chosen, reply_timeout_s=0.3
        ),
    )


@pytest.fixture
def by_id_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "by-id"
    directory.mkdir()
    return directory


@pytest.fixture
def box() -> Iterator[BoxOnAPty]:
    pretend_box = BoxOnAPty()
    yield pretend_box
    pretend_box.close()


def link(by_id_directory: Path, name: str, target: str) -> Path:
    entry = by_id_directory / name
    entry.symlink_to(target)
    return entry


def test_a_box_behind_a_candidate_name_is_found(by_id_directory: Path, box: BoxOnAPty) -> None:
    link(by_id_directory, MICROPYTHON_BOARD, box.port_path)
    watch = BoxWatch(by_id_directory, None)
    watch.look_once()
    status = watch.snapshot()
    assert status["box"]["state"] == "found"
    assert status["box"]["board"] == "esp32-s3"
    assert status["box"]["outputs"] == ["bluetooth"]
    assert status["serial_devices"] == [{"name": MICROPYTHON_BOARD, "kind": "box-candidate"}]


def test_a_toolhead_is_listed_and_never_spoken_to(by_id_directory: Path, box: BoxOnAPty) -> None:
    # The pretend box sits behind a Klipper name: if the watch ever opened it, box.heard says so.
    link(by_id_directory, TOOLHEAD, box.port_path)
    watch = BoxWatch(by_id_directory, None)
    watch.look_once()
    assert box.heard == []
    assert watch.snapshot()["box"]["state"] == "no-box"
    assert watch.snapshot()["serial_devices"] == [{"name": TOOLHEAD, "kind": "klipper"}]


def test_a_pinned_port_is_found_with_no_by_id_directory(tmp_path: Path, box: BoxOnAPty) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path)
    watch.look_once()
    assert watch.snapshot()["box"]["state"] == "found"


def test_a_box_that_stops_answering_is_dropped_and_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    answering = {"yes": True}
    fickle_box = BoxOnAPty(
        lambda request_line: "box layer-intervalometer 0.1.0 board=esp32-s3 outputs=bluetooth"
        if answering["yes"]
        else None
    )
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", fickle_box.port_path)
        watch.look_once()
        assert watch.snapshot()["box"]["state"] == "found"
        answering["yes"] = False
        monkeypatch.setattr(box_watch, "RECHECK_INTERVAL_S", 0.0)
        watch.look_once()
        assert watch.snapshot()["box"]["state"] == "not-answering"
        assert watch.line is None
    finally:
        fickle_box.close()


def test_a_port_that_cannot_be_opened_is_reported(tmp_path: Path) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", str(tmp_path / "no-such-port"))
    watch.look_once()
    assert watch.snapshot()["box"]["state"] == "could-not-open"


def test_a_test_shot_fires_the_found_box_and_numbers_each_shot(
    tmp_path: Path, box: BoxOnAPty
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path)
    watch.look_once()
    first = watch.fire_test_shot()
    second = watch.fire_test_shot()
    assert first == {"outcome": "fired", "shot": 1, "outputs": {"bluetooth": "ok"}}
    assert second["shot"] == 2
    assert box.heard[-2:] == ["fire 1", "fire 2"]
    assert watch.snapshot()["box"]["state"] == "found"


def test_a_shot_for_a_print_fires_the_box_and_shares_the_numbering(
    tmp_path: Path, box: BoxOnAPty
) -> None:
    # A test shot and a layer shot in one service run must never carry the same number, or the
    # box's late answer to one could be taken for the other.
    watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path)
    watch.look_once()
    assert watch.fire_test_shot()["shot"] == 1
    assert watch.fire_shot("layer 0 shot") == {
        "outcome": "fired",
        "shot": 2,
        "outputs": {"bluetooth": "ok"},
    }
    assert box.heard[-2:] == ["fire 1", "fire 2"]


def test_a_test_shot_with_no_box_sends_nothing_anywhere(
    by_id_directory: Path, box: BoxOnAPty
) -> None:
    link(by_id_directory, TOOLHEAD, box.port_path)
    watch = BoxWatch(by_id_directory, None)
    watch.look_once()
    assert watch.fire_test_shot() == {"outcome": "no-box"}
    assert box.heard == []


def test_a_box_that_does_not_answer_a_test_shot_is_dropped(tmp_path: Path) -> None:
    # It answers hello and then goes quiet: the next shot starts with hello again (DESIGN.md 5).
    hello_only = BoxOnAPty(
        lambda request_line: "box layer-intervalometer 0.1.0 board=esp32-s3 outputs=bluetooth"
        if request_line == "hello"
        else None
    )
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", hello_only.port_path)
        watch.look_once()
        shot = watch.fire_test_shot()
        assert shot == {"outcome": "no-answer", "shot": 1}
        assert watch.line is None
        assert watch.snapshot()["box"]["state"] == "not-answering"
        assert watch.fire_test_shot() == {"outcome": "no-box"}
    finally:
        hello_only.close()


def test_a_shot_on_a_box_unplugged_under_the_open_port_is_unanswered_and_the_box_dropped(
    tmp_path: Path,
) -> None:
    # 2026-12-18: the box was unplugged and plugged back under the same name; the flush before
    # the test shot raised termios.error (EIO), which no handler caught, and the page got a 502.
    unplugged_box = BoxOnAPty()
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", unplugged_box.port_path)
        watch.look_once()
        unplugged_box.unplug()
        assert watch.fire_test_shot()["outcome"] == "no-answer"
        assert watch.line is None
        assert watch.snapshot()["box"]["state"] == "not-answering"
    finally:
        unplugged_box.close()


def test_a_box_unplugged_and_back_under_the_same_name_is_dropped_at_the_recheck_and_found_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The same day, the same error stopped the box watch's own thread at its recheck: the port's
    # name was there again (the same box, plugged back), but the open descriptor was dead.
    by_id_name = tmp_path / "usb-Espressif_USB_JTAG_serial_debug_unit_00:00:00:00:00:AA-if00"
    first_plug = BoxOnAPty()
    second_plug = BoxOnAPty()
    try:
        by_id_name.symlink_to(first_plug.port_path)
        watch = BoxWatch(tmp_path / "no-by-id-here", str(by_id_name))
        watch.look_once()
        assert watch.snapshot()["box"]["state"] == "found"
        first_plug.unplug()
        by_id_name.unlink()
        by_id_name.symlink_to(second_plug.port_path)
        monkeypatch.setattr(box_watch, "RECHECK_INTERVAL_S", 0.0)
        watch.look_once()
        assert watch.line is None
        assert watch.snapshot()["box"]["state"] == "not-answering"
        watch.look_once()
        assert watch.snapshot()["box"]["state"] == "found"
    finally:
        first_plug.close()
        second_plug.close()


def test_a_test_shot_reads_a_box_that_answers_in_pieces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        box_watch,
        "fire",
        lambda line, shot_number, chosen=None: box_shot.fire(
            line, shot_number, chosen, reply_timeout_s=2.0
        ),
    )
    chunky_box = BoxOnAPty(in_pieces=True)
    try:
        watch = BoxWatch(tmp_path / "no-by-id-here", chunky_box.port_path)
        watch.look_once()
        assert watch.fire_test_shot() == {
            "outcome": "fired",
            "shot": 1,
            "outputs": {"bluetooth": "ok"},
        }
        assert watch.snapshot()["box"]["state"] == "found"
    finally:
        chunky_box.close()


def test_each_shot_carries_the_choice_read_for_the_found_box(
    tmp_path: Path, box: BoxOnAPty
) -> None:
    # 0.0.20: the choice is asked for on every shot, with the box as found, so a change saved on
    # the page reaches the next shot.
    seen_boxes: list[dict[str, object]] = []

    def choice(found: dict[str, object]) -> list[str] | None:
        seen_boxes.append(found)
        return ["bluetooth"]

    watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path, output_choice=choice)
    watch.look_once()
    watch.fire_test_shot()
    assert box.heard[-1] == "fire 1 bluetooth"
    assert seen_boxes[-1]["state"] == "found"
    assert seen_boxes[-1]["outputs"] == ["bluetooth"]


def test_with_every_output_switched_off_nothing_is_sent_and_it_says_so(
    tmp_path: Path, box: BoxOnAPty
) -> None:
    watch = BoxWatch(tmp_path / "no-by-id-here", box.port_path, output_choice=lambda found: [])
    watch.look_once()
    heard_before = list(box.heard)
    assert watch.fire_test_shot() == {"outcome": "nothing-chosen"}
    assert box.heard == heard_before
    assert watch.snapshot()["box"]["state"] == "found"
