# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A camera Home Assistant knows as where the webcam's pictures come from (0.8.0), against a
pretend Home Assistant on loopback: the token sent as Home Assistant asks, the address taken
whole (no port assumed), one ask per shot, the camera entities listed, and the token never handed
back."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from home_assistant_stand_in import (
    FAKE_TOKEN,
    PICTURE,
    PROTECT_ENTITY,
    STREAM_ENTITY,
    home_assistant,
)
from layer_intervalometer.home_assistant_source import (
    HomeAssistantSource,
    chosen_home_assistant_camera,
)
from layer_intervalometer.network_camera import ConsoleCamera
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.protect_source import ProtectSource
from layer_intervalometer.service_parts import token_file_beside
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.shot_spacing import TEST_SHOT
from layer_intervalometer.webcam_output import WebcamOutput
from layer_intervalometer.webcam_pictures import WebcamPictures
from layer_intervalometer.webcam_snapshot import SnapshotError


def source_for(camera: ConsoleCamera | None, token: str = FAKE_TOKEN) -> HomeAssistantSource:
    kept = NetworkCameraKey(None)
    if token:
        kept.save(token)
    return HomeAssistantSource(kept, lambda: camera)


def test_a_picture_is_asked_once_with_the_token_as_a_bearer() -> None:
    with home_assistant() as (address, record):
        camera = ConsoleCamera(address, STREAM_ENTITY)
        assert source_for(camera).picture(camera) == PICTURE
    assert record.requests == [(f"/api/camera_proxy/{STREAM_ENTITY}", "Bearer " + FAKE_TOKEN)]


def test_the_address_is_taken_whole_with_no_port_assumed() -> None:
    # His Home Assistant OS answers on port 80 (2026-12-17): nothing may add 8123.
    with home_assistant() as (address, record):
        camera = ConsoleCamera(address + "/", PROTECT_ENTITY)
        assert source_for(camera).picture(camera) == PICTURE
    assert record.paths() == [f"/api/camera_proxy/{PROTECT_ENTITY}"]


def test_a_wrong_token_an_unknown_entity_and_a_missing_token_each_say_why() -> None:
    with home_assistant() as (address, record):
        known = ConsoleCamera(address, STREAM_ENTITY)
        assert source_for(known, "not-the-token").picture(known) == "home-assistant-token-refused"
        unknown = ConsoleCamera(address, "camera.gone")
        assert source_for(unknown).picture(unknown) == "home-assistant-http-404"
        asked_before = len(record.requests)
        assert source_for(known, token="").picture(known) == "home-assistant-no-token"
        nameless = ConsoleCamera(address, "")
        assert source_for(nameless).picture(nameless) == "home-assistant-no-camera"
        assert len(record.requests) == asked_before
        silent = ConsoleCamera("http://127.0.0.1:9", STREAM_ENTITY)
        assert source_for(silent).picture(silent) == "home-assistant-unreachable"


def test_an_https_address_on_a_plain_http_home_assistant_says_to_use_http() -> None:
    # His first try on 2026-12-17: https://10.0.1.16 on a Home Assistant answering plain http.
    with home_assistant() as (address, record):
        camera = ConsoleCamera(address.replace("http://", "https://"), STREAM_ENTITY)
        assert source_for(camera).picture(camera) == "home-assistant-not-https"
        with pytest.raises(SnapshotError) as refused:
            source_for(None).cameras(camera.address, own_certificate=True)
        assert refused.value.reason == "home-assistant-not-https"
    assert record.requests == []


def test_only_camera_entities_are_listed_named_by_their_friendly_name() -> None:
    with home_assistant() as (address, _):
        listed = source_for(None).cameras(address, own_certificate=True)
    assert listed == [
        {"id": PROTECT_ENTITY, "name": "G3 Instant High resolution channel"},
        {"id": STREAM_ENTITY, "name": STREAM_ENTITY},
    ]


def test_the_page_is_told_whether_a_token_is_set_and_never_the_token(tmp_path: Path) -> None:
    with home_assistant() as (address, _):
        camera = ConsoleCamera(address, STREAM_ENTITY)
        webcam = WebcamOutput(
            WebcamPictures(tmp_path / "webcam", free_space_floor=0), lambda: "", find_nodes=list
        )
        unchosen_protect = ProtectSource(NetworkCameraKey(None), lambda: None)
        webcam.consoles = (unchosen_protect, source_for(camera))
        assert webcam.available()
        _, fired = webcam.fire(1, TEST_SHOT)
        report = webcam.report()
    assert fired == ["webcam"] and webcam.last_result == "ok"
    assert report["last_source"] == "Home Assistant"
    assert report["network_camera"] == {"chosen": True, "key_set": True, "small_only": False}
    assert report["last_size"] == [1920, 1080]
    assert isinstance(report["last_answer_s"], float)
    assert FAKE_TOKEN not in json.dumps(report)


def test_the_settings_choose_home_assistant_only_when_its_kind_is_home_assistant() -> None:
    assert chosen_home_assistant_camera(IntervalometerSettings()) is None
    protect = IntervalometerSettings(network_camera_kind="protect", network_camera_id="x")
    assert chosen_home_assistant_camera(protect) is None
    settings = IntervalometerSettings(
        network_camera_kind="home_assistant",
        network_camera_address="http://192.0.2.16",
        network_camera_id=STREAM_ENTITY,
    )
    assert chosen_home_assistant_camera(settings) == ConsoleCamera(
        "http://192.0.2.16", STREAM_ENTITY, own_certificate=True
    )


def test_the_token_has_a_file_of_its_own_beside_protects_key(tmp_path: Path) -> None:
    key_file = tmp_path / "var" / "network-camera-key"
    token_file = token_file_beside(key_file)
    assert token_file == tmp_path / "var" / "home-assistant-token"
    assert token_file_beside(None) is None
    NetworkCameraKey(token_file).save(FAKE_TOKEN)
    assert NetworkCameraKey(key_file).read() == ""
