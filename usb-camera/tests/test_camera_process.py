# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The camera in a child process: a crash is one shot's answer, never the companion's end."""

from __future__ import annotations

import time

import pretend_children
from layer_intervalometer_usb.camera_process import CRASHED, RESTARTING, CameraProcess

# A spawned child starts a fresh interpreter: a generous time for its first answer.
FIRST_REPLY_S = 5.0


def test_a_shot_goes_to_the_child_and_its_answer_comes_back() -> None:
    camera = CameraProcess(pretend_children.answer_ok, reply_timeout_s=FIRST_REPLY_S)
    try:
        assert camera.fire(1) == "ok"
        assert camera.fire(2) == "ok"
    finally:
        camera.stop()
    assert camera.child is None


def test_a_crash_is_that_shot_answered_crashed_and_the_next_shot_gets_a_new_child() -> None:
    camera = CameraProcess(
        pretend_children.crash_on_shot_one, reply_timeout_s=FIRST_REPLY_S, restart_gap_s=0.0
    )
    try:
        assert camera.fire(1) == CRASHED
        assert camera.child is None
        assert camera.fire(2) == "ok"
    finally:
        camera.stop()


def test_a_child_crashing_again_at_once_is_not_restarted_before_the_gap() -> None:
    camera = CameraProcess(
        pretend_children.crash_on_shot_one, reply_timeout_s=FIRST_REPLY_S, restart_gap_s=60.0
    )
    try:
        assert camera.fire(1) == CRASHED
        assert camera.fire(2) == RESTARTING
    finally:
        camera.stop()


def test_a_late_answer_is_slow_and_never_taken_for_the_next_shot() -> None:
    camera = CameraProcess(pretend_children.answer_late, reply_timeout_s=FIRST_REPLY_S)
    try:
        assert camera.fire(1) == "late-1"  # the child is up
        camera.reply_timeout_s = 0.2
        assert camera.fire(2) == "slow"
        camera.reply_timeout_s = FIRST_REPLY_S
        # The same shot number again: only the answer to this request counts.
        assert camera.fire(2) == "late-2"
        time.sleep(0.1)
        assert camera.connection is not None
        assert not camera.connection.poll(0.7)  # nothing stale left in the pipe
    finally:
        camera.stop()


def test_the_watch_starts_a_child_before_any_shot() -> None:
    camera = CameraProcess(pretend_children.answer_ok, reply_timeout_s=FIRST_REPLY_S)
    try:
        with camera.lock:
            camera.running_connection()
        assert camera.child_alive()
    finally:
        camera.stop()


def test_the_open_camera_is_read_from_the_child_without_the_pipe() -> None:
    camera = CameraProcess(pretend_children.a_camera_is_open, reply_timeout_s=FIRST_REPLY_S)
    try:
        assert camera.camera_model() is None  # no child yet
        assert camera.fire(1) == "ok"  # the child is up and has written its camera
        assert camera.camera_model() == "Nikon DSC D7000"
    finally:
        camera.stop()
    assert camera.camera_model() is None


def test_a_crashed_child_leaves_no_camera_behind() -> None:
    camera = CameraProcess(
        pretend_children.crash_on_shot_one, reply_timeout_s=FIRST_REPLY_S, restart_gap_s=60.0
    )
    try:
        assert camera.fire(1) == CRASHED
        assert camera.camera_model() is None
    finally:
        camera.stop()
