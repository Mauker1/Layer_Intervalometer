# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The settings: their defaults, a posted change checked strictly, a saved file read leniently."""

from __future__ import annotations

from typing import Any

import pytest
from layer_intervalometer.request_body import BadRequestError
from layer_intervalometer.settings import (
    IntervalometerSettings,
    changed_settings,
    settings_from_saved,
)

DEFAULTS = IntervalometerSettings()


def test_pictures_start_off_and_the_rest_as_designed() -> None:
    # Your call on 2026-11-25: nothing fires during a print until it is switched on.
    assert DEFAULTS.as_report() == {
        "take_pictures": False,
        "shot_mode": "per-layer",
        "every_n_layers": 1,
        "print_interval_s": 10.0,
        "video_length_s": 10.0,
        "video_fps": 30,
        "minimum_gap_s": 2.0,
        "frame_at_print_end": True,
        "park_for_shots": False,
        "park_x": -1.0,
        "park_y": -1.0,
        "park_lift_mm": 2.0,
        "park_dwell_s": 1.5,
        # 0.5.0, his call of 2026-12-09: the macro's own default, the floor the U1 tests proved.
        "builtin_settle_s": 1.5,
        "builtin_frames": "every-frame",
        # 0.9.0, his call of 2026-12-18: straight on from the spot after a park.
        "park_way_back": "straight-on",
        "timer_interval_s": 10.0,
        "timer_stop_after_h": 8.0,
        "timer_during_a_print": "both-fire",
        # 0.0.20, his calls of 2026-12-02: every output fires, and every code, Nikon's first.
        "outputs_off": [],
        # 0.0.26, his call of 2026-12-03: the servo fires only once switched on.
        "outputs_on": [],
        "infrared_codes": ["nikon", "canon", "pentax", "sony"],
        "camera_confirmed_on_port": "",
        "misses_acknowledged_for": 0.0,
        "print_card_cleared_at": 0.0,
        "webcam_snapshot_url": "",
        "network_camera_kind": "",
        "network_camera_address": "",
        "network_camera_id": "",
        "network_camera_own_certificate": True,
        "box_faults_cleared": "",
        "usb_camera_faults_cleared": "",
    }


def test_a_change_applies_what_was_posted_and_keeps_the_rest() -> None:
    changed = changed_settings(DEFAULTS, {"take_pictures": True, "every_n_layers": 5})
    assert changed.take_pictures is True
    assert changed.every_n_layers == 5
    assert changed.minimum_gap_s == DEFAULTS.minimum_gap_s
    assert changed.frame_at_print_end is True


def test_a_whole_number_of_seconds_is_taken_as_seconds() -> None:
    assert changed_settings(DEFAULTS, {"minimum_gap_s": 3}).minimum_gap_s == 3.0


@pytest.mark.parametrize(
    ("posted", "named"),
    [
        ({"take_pictures": "yes"}, "take_pictures must be true or false"),
        ({"take_pictures": 1}, "take_pictures must be true or false"),
        ({"every_n_layers": 0}, "every_n_layers must be from 1 to 1000"),
        ({"every_n_layers": 2.5}, "every_n_layers must be a whole number"),
        ({"every_n_layers": True}, "every_n_layers must be a whole number"),
        ({"minimum_gap_s": -1}, "minimum_gap_s must be from 0 to 60 seconds"),
        ({"minimum_gap_s": 61}, "minimum_gap_s must be from 0 to 60 seconds"),
        ({"minimum_gap_s": "2"}, "minimum_gap_s must be a number of seconds"),
        ({"shot_mode": "sometimes"}, "shot_mode must be one of per-layer, time, video-length"),
        ({"print_interval_s": 0.5}, "print_interval_s must be from 1 to 3600 seconds"),
        ({"timer_interval_s": 3601}, "timer_interval_s must be from 1 to 3600 seconds"),
        ({"timer_stop_after_h": -1}, "timer_stop_after_h must be from 0 to 72 hours"),
        (
            {"timer_during_a_print": "stop"},
            "timer_during_a_print must be one of both-fire, pause-timer",
        ),
        ({"camera_confirmed_on_port": 7}, "camera_confirmed_on_port must be text"),
        (
            {"camera_confirmed_on_port": "port\nwith a line end"},
            "camera_confirmed_on_port must be a port name of printable text",
        ),
        ({"misses_acknowledged_for": -1}, "misses_acknowledged_for must be from 0 to"),
        ({"video_length_s": 0.5}, "video_length_s must be from 1 to 3600 seconds"),
        ({"video_fps": 30.5}, "video_fps must be a whole number"),
        ({"video_fps": 121}, "video_fps must be from 1 to 120 frames a second"),
        ({"park_for_shots": "on"}, "park_for_shots must be true or false"),
        ({"park_x": -2}, "park_x must be from -1 to 2000 millimetres"),
        ({"park_y": 2001}, "park_y must be from -1 to 2000 millimetres"),
        ({"park_lift_mm": 21}, "park_lift_mm must be from 0 to 20 millimetres"),
        ({"park_dwell_s": 0.2}, "park_dwell_s must be from 0.5 to 10 seconds"),
        ({"builtin_settle_s": 1.4}, "builtin_settle_s must be from 1.5 to 10 seconds"),
        (
            {"builtin_frames": "sometimes"},
            "builtin_frames must be one of every-frame, picture-layers, in-place",
        ),
        ({"outputs_off": "cable"}, "outputs_off must be a list of bluetooth, cable, infrared, usb"),
        (
            {"outputs_off": ["servo"]},
            "outputs_off must be a list of bluetooth, cable, infrared, usb",
        ),
        ({"outputs_off": ["cable", "cable"]}, "outputs_off must name each of"),
        ({"infrared_codes": ["fuji"]}, "infrared_codes must be a list of nikon, canon, pentax"),
        ({"infrared_codes": ["canon", "canon"]}, "infrared_codes must name each of"),
        ({"webcam_snapshot_url": "webcam/snap"}, "must start with /, http:// or https://"),
        ({"webcam_snapshot_url": "/a b"}, "one address of printable text with no spaces"),
        ({"webcam_snapshot_url": 5}, "webcam_snapshot_url must be text"),
        # 0.7.3: a camera's stream address is refused with what to give instead.
        (
            {"webcam_snapshot_url": "rtsp://cam.example:554/stream1"},
            "rtsp., not a picture: give the camera's snapshot address",
        ),
        ({"webcam_snapshot_url": "RTSPS://cam.example/s"}, "is a video stream"),
        # 0.8.0: a camera's console.
        (
            {"network_camera_kind": "nest"},
            "network_camera_kind must be one of , protect, home_assistant",
        ),
        ({"network_camera_address": "console.example"}, "must start with https:// or http://"),
        ({"network_camera_address": "https://a b"}, "one address of printable text"),
        ({"network_camera_id": "../cameras"}, "a camera's id as its console lists it"),
        ({"network_camera_own_certificate": "yes"}, "must be true or false"),
        ({"box_faults_cleared": "three"}, "box_faults_cleared must be <count>:<milliseconds>"),
        ({"shutter_hold_ms": 150}, "no such setting: shutter_hold_ms"),
        ({}, "the post names no setting to change"),
    ],
)
def test_a_change_that_is_wrong_is_refused_with_the_reason(
    posted: dict[str, Any], named: str
) -> None:
    with pytest.raises(BadRequestError, match=named):
        changed_settings(DEFAULTS, posted)


def test_a_refused_change_changes_nothing_even_where_it_was_right() -> None:
    with pytest.raises(BadRequestError):
        changed_settings(DEFAULTS, {"take_pictures": True, "every_n_layers": 0})
    # Settings are values: the defaults object was never changed, and nothing half-applied.
    assert DEFAULTS.take_pictures is False


def test_a_saved_file_keeps_what_is_valid_and_defaults_the_rest() -> None:
    saved = {
        "take_pictures": True,
        "every_n_layers": 0,
        "minimum_gap_s": "slow",
        "a_setting_from_a_newer_version": 7,
    }
    restored = settings_from_saved(saved)
    assert restored.take_pictures is True
    assert restored.every_n_layers == DEFAULTS.every_n_layers
    assert restored.minimum_gap_s == DEFAULTS.minimum_gap_s


def test_an_empty_file_is_the_defaults() -> None:
    assert settings_from_saved({}) == DEFAULTS


def test_the_time_modes_can_be_chosen() -> None:
    changed = changed_settings(
        DEFAULTS,
        {"shot_mode": "time", "print_interval_s": 30, "timer_during_a_print": "pause-timer"},
    )
    assert changed.shot_mode == "time"
    assert changed.print_interval_s == 30.0
    assert changed.timer_during_a_print == "pause-timer"


def test_a_timer_limit_of_zero_means_no_limit_and_is_allowed() -> None:
    assert changed_settings(DEFAULTS, {"timer_stop_after_h": 0}).timer_stop_after_h == 0.0


def test_the_pages_acknowledgements_are_kept_with_the_settings() -> None:
    # 0.0.12: the Yes to "did your camera take it" and the missed shots seen hold on every device.
    port = "/dev/serial/by-id/usb-Espressif_EXAMPLE-if00"
    acknowledged = changed_settings(
        DEFAULTS, {"camera_confirmed_on_port": port, "misses_acknowledged_for": 1795950000.5}
    )
    read_back = settings_from_saved(acknowledged.as_report())
    assert read_back.camera_confirmed_on_port == port
    assert read_back.misses_acknowledged_for == 1795950000.5
    assert read_back.take_pictures is False


def test_parking_and_its_spot_can_be_set() -> None:
    posted = {"park_for_shots": True, "park_x": 10, "park_y": 250.5, "park_dwell_s": 2}
    changed = changed_settings(DEFAULTS, posted)
    assert changed.park_for_shots is True
    assert (changed.park_x, changed.park_y, changed.park_dwell_s) == (10.0, 250.5, 2.0)


def test_the_outputs_and_the_codes_keep_the_order_posted() -> None:
    # 0.0.20, his calls of 2026-12-02: the codes are sent in the order he sets.
    changed = changed_settings(
        DEFAULTS, {"outputs_off": ["bluetooth"], "infrared_codes": ["canon", "nikon"]}
    )
    assert changed.outputs_off == ("bluetooth",)
    assert changed.infrared_codes == ("canon", "nikon")
    assert changed.as_report()["infrared_codes"] == ["canon", "nikon"]


def test_no_code_chosen_is_allowed_and_sends_no_infrared() -> None:
    assert changed_settings(DEFAULTS, {"infrared_codes": []}).infrared_codes == ()


def test_saved_outputs_come_back_as_they_were_written() -> None:
    saved = {"outputs_off": ["cable"], "infrared_codes": ["canon"]}
    settings = settings_from_saved(saved)
    assert settings.outputs_off == ("cable",)
    assert settings.infrared_codes == ("canon",)
    every_code = ("nikon", "canon", "pentax", "sony")
    assert settings_from_saved({"infrared_codes": ["fuji"]}).infrared_codes == every_code


def test_the_servo_is_switched_on_with_outputs_on_and_nothing_else() -> None:
    assert changed_settings(DEFAULTS, {"outputs_on": ["servo"]}).outputs_on == ("servo",)
    with pytest.raises(BadRequestError, match="outputs_on must be a list of servo"):
        changed_settings(DEFAULTS, {"outputs_on": ["cable"]})


def test_outputs_saved_before_the_servo_leave_it_off() -> None:
    # A file from 0.0.20 to 0.0.25 names no servo in outputs_off; the servo must stay off.
    settings = settings_from_saved({"outputs_off": [], "infrared_codes": ["nikon"]})
    assert settings.outputs_on == ()


def test_a_snapshot_address_and_a_cleared_faults_line_are_kept_as_posted() -> None:
    # 0.7.0: a path on the printer's web server, a full address, or nothing for the webcam itself.
    for address in ("/webcam/?action=snapshot", "http://192.0.2.10:8082/snapshot.jpg", ""):
        assert changed_settings(DEFAULTS, {"webcam_snapshot_url": address}).webcam_snapshot_url == (
            address
        )
    cleared = changed_settings(DEFAULTS, {"usb_camera_faults_cleared": "3:35120"})
    assert cleared.usb_camera_faults_cleared == "3:35120"
    assert changed_settings(DEFAULTS, {"box_faults_cleared": "1:"}).box_faults_cleared == "1:"


def test_a_protect_camera_is_kept_as_posted_and_its_key_is_no_setting() -> None:
    # 0.8.0: the console, its camera and the own certificate tick are settings; the key is not.
    posted = {
        "network_camera_kind": "protect",
        "network_camera_address": "https://192.0.2.1",
        "network_camera_id": "6628aaaa0000000000000001",
        "network_camera_own_certificate": False,
    }
    changed = changed_settings(DEFAULTS, posted)
    assert changed.network_camera_kind == "protect"
    assert changed.network_camera_address == "https://192.0.2.1"
    assert changed.network_camera_id == "6628aaaa0000000000000001"
    assert changed.network_camera_own_certificate is False
    assert not any("key" in name for name in changed.as_report())


def test_a_home_assistant_camera_entity_is_kept_as_posted() -> None:
    # 0.8.0: an entity id carries Home Assistant's area and channel, longer than a Protect id.
    entity = "camera.bedroom_g3_instant_high_resolution_channel_" + "x" * 150
    posted = {
        "network_camera_kind": "home_assistant",
        "network_camera_address": "http://192.0.2.16",
        "network_camera_id": entity,
    }
    changed = changed_settings(DEFAULTS, posted)
    assert changed.network_camera_kind == "home_assistant"
    assert changed.network_camera_address == "http://192.0.2.16"
    assert changed.network_camera_id == entity
