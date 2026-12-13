# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The companion's answers, in the box's line protocol."""

from __future__ import annotations

from layer_intervalometer_usb import SERVICE_VERSION
from layer_intervalometer_usb.answers import CompanionCamera, answer_to


def never_fired(shot_number: int) -> str:
    raise AssertionError(f"fired shot {shot_number} for a request that was not a fire")


def no_camera() -> str | None:
    return None


def test_hello_says_a_box_with_one_output_usb() -> None:
    assert answer_to("hello", CompanionCamera(never_fired, no_camera)) == (
        f"box layer-intervalometer {SERVICE_VERSION} board=usb-camera outputs=usb"
    )


def test_the_hello_answer_has_the_five_words_the_plugin_reads() -> None:
    words = answer_to("hello", CompanionCamera(never_fired, no_camera)).split()
    assert len(words) == 5
    assert words[2].split(".")[0] == "0"  # a firmware major the plugin knows


def test_fire_fires_once_and_carries_the_number_back() -> None:
    fired: list[int] = []

    def fire_camera(shot_number: int) -> str:
        fired.append(shot_number)
        return "ok"

    assert answer_to("fire 42", CompanionCamera(fire_camera, no_camera)) == "fired 42 usb=ok"
    assert fired == [42]


def test_a_reason_goes_into_the_fired_line() -> None:
    answer = answer_to("fire 7", CompanionCamera(lambda shot_number: "no-camera", no_camera))
    assert answer == "fired 7 usb=no-camera"


def test_status_forget_and_anything_else_are_unknown_and_fire_nothing() -> None:
    for request_line in ("status", "forget", "fire", "fire x", "fire 1 2", "exit-to-prompt", "?"):
        assert answer_to(request_line, CompanionCamera(never_fired, no_camera)) == "unknown"


def test_camera_says_which_camera_is_open_and_fires_nothing() -> None:
    # 0.3.0: the page can say a camera is there before any shot.
    with_a_camera = CompanionCamera(never_fired, lambda: "Canon EOS 1000D")
    assert answer_to("camera", with_a_camera) == (
        "camera present=yes model=Canon EOS 1000D"
    )


def test_camera_says_no_when_none_is_open() -> None:
    assert answer_to("camera", CompanionCamera(never_fired, no_camera)) == "camera present=no"


def test_picture_keeps_the_latest_picture_and_says_how_it_went() -> None:
    answer = answer_to("picture", CompanionCamera(never_fired, no_camera, lambda: "raw-only"))
    assert answer == "picture raw-only"


def test_card_is_answered_from_what_the_camera_process_last_saw() -> None:
    def fire(shot_number: int) -> str:
        raise AssertionError("nothing is fired for a card request")

    def model() -> str | None:
        return "Canon EOS 1000D"

    def card_answer(has_card: bool | None) -> str:
        return answer_to("card", CompanionCamera(fire, model, card=lambda: has_card))

    assert [card_answer(has_card) for has_card in (True, False, None)] == [
        "card yes",
        "card no",
        "card unknown",
    ]
    without_card = CompanionCamera(fire, model)
    assert answer_to("card", without_card) == "unknown", "with no card source, as before"


def test_sends_pictures_says_whether_the_open_camera_sends_any() -> None:
    def sends_pictures_answer(pictures_word: str | None) -> str:
        asking = CompanionCamera(never_fired, no_camera, pictures=lambda: pictures_word)
        return answer_to("sends-pictures", asking)

    assert [sends_pictures_answer(word) for word in ("yes", "chdk-no-pictures", None)] == [
        "sends-pictures yes",
        "sends-pictures chdk-no-pictures",
        "sends-pictures unknown",
    ]
    without_source = CompanionCamera(never_fired, no_camera)
    assert answer_to("sends-pictures", without_source) == "unknown", "as a 0.4.1 companion answers"
