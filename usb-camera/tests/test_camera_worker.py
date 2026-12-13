# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The thread that owns the camera, with a pretend camera."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from layer_intervalometer_usb.camera import Camera, CameraError
from layer_intervalometer_usb.camera_worker import LOOK_INTERVAL_S, CameraWorker
from layer_intervalometer_usb.fault_log import Fault
from layer_intervalometer_usb.latest_picture import PictureShelf
from pretend_camera import PretendCamera, ToldNews


def running(worker: CameraWorker) -> threading.Thread:
    thread = threading.Thread(target=worker.run, daemon=True)
    thread.start()
    return thread


@pytest.fixture
def camera() -> PretendCamera:
    return PretendCamera()


@pytest.fixture
def worker(camera: PretendCamera) -> Iterator[CameraWorker]:
    camera_worker = CameraWorker(lambda: camera)
    thread = running(camera_worker)
    yield camera_worker
    camera_worker.stop()
    thread.join(timeout=2)


def test_a_shot_triggers_the_camera(worker: CameraWorker, camera: PretendCamera) -> None:
    assert worker.fire(1, deadline_s=1.0) == "ok"
    assert camera.triggers == 1


def test_no_camera_is_said_and_nothing_raises() -> None:
    camera_worker = CameraWorker(lambda: None)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "no-camera"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_camera_that_fails_is_let_go_and_its_reason_said() -> None:
    failing = PretendCamera(trigger_fails_with="gphoto2-7")
    camera_worker = CameraWorker(lambda: failing)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(3, deadline_s=1.0) == "error-gphoto2-7"
        assert failing.closed
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_camera_that_cannot_be_opened_is_no_camera() -> None:
    def refuse() -> Camera | None:
        raise CameraError("gphoto2-53")

    camera_worker = CameraWorker(refuse)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "no-camera"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_slow_trigger_answers_slow_and_the_next_shot_busy_until_it_ends() -> None:
    slow = PretendCamera(trigger_takes_s=0.5)
    camera_worker = CameraWorker(lambda: slow)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=0.1) == "slow"
        assert camera_worker.fire(2, deadline_s=0.1) == "busy"
        assert camera_worker.fire(3, deadline_s=2.0) in ("busy", "ok")
        thread.join(timeout=0.6)
        assert slow.triggers >= 1
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_an_unexpected_failure_is_one_shot_with_its_name(
    worker: CameraWorker, camera: PretendCamera, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_trigger() -> None:
        raise ValueError("pretend")

    monkeypatch.setattr(camera, "trigger", broken_trigger)
    assert worker.fire(1, deadline_s=1.0) == "error-ValueError"
    monkeypatch.undo()
    assert worker.fire(2, deadline_s=1.0) == "ok"


def test_a_new_file_is_logged_against_the_last_shot(
    worker: CameraWorker, camera: PretendCamera, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="bespok3d.layer_intervalometer_usb")
    logging.getLogger("bespok3d").propagate = True
    assert worker.fire(5, deadline_s=1.0) == "ok"
    camera.files_to_add.append("/store_00020001/DCIM/100CANON/IMG_0001.JPG")
    for _ in range(50):
        if any("IMG_0001.JPG" in message for message in caplog.messages):
            break
        threading.Event().wait(0.02)
    assert "shot 5: /store_00020001/DCIM/100CANON/IMG_0001.JPG is on the camera" in caplog.messages


def test_events_are_read_only_in_the_window_after_a_shot() -> None:
    counting = CountingCamera()
    camera_worker = CameraWorker(lambda: counting)
    thread = running(camera_worker)
    try:
        threading.Event().wait(0.5)
        assert counting.event_reads == 0  # idle with a camera open: left alone
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
        threading.Event().wait(0.3)
        assert counting.event_reads > 0
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


class CountingCamera(PretendCamera):
    def __init__(self) -> None:
        super().__init__()
        self.event_reads = 0

    def next_file_added(self, timeout_ms: int) -> str | None:
        self.event_reads += 1
        return super().next_file_added(timeout_ms)


def test_late_capture_logs_its_file_once_without_event_polling(
    caplog: pytest.LogCaptureFixture,
) -> None:
    finish_capture = threading.Event()
    entered_capture = threading.Event()

    class FileCamera(CountingCamera):
        def trigger(self) -> str:
            self.triggers += 1
            entered_capture.set()
            assert finish_capture.wait(2)
            return "/DCIM/capture.jpg"

    camera = FileCamera()
    worker = CameraWorker(lambda: camera)
    caplog.set_level(logging.INFO, logger="bespok3d.layer_intervalometer_usb")
    thread = running(worker)
    try:
        assert worker.fire(5, deadline_s=0.05) == "slow"
        assert entered_capture.wait(1)
        assert worker.fire(6) == "busy"
        finish_capture.set()
    finally:
        finish_capture.set()
        worker.stop()
        thread.join(timeout=2)
    assert camera.triggers == 1
    assert camera.event_reads == 0
    assert caplog.messages.count("shot 5: /DCIM/capture.jpg is on the camera") == 1
    assert "shot 5: the camera had not confirmed the shot after 0.05 s" in caplog.messages


def test_synchronous_capture_ends_the_event_window(monkeypatch: pytest.MonkeyPatch) -> None:
    camera = CountingCamera()
    worker = CameraWorker(lambda: camera)
    assert worker.fire_now(1) == "ok"
    monkeypatch.setattr(camera, "trigger", lambda: "/DCIM/capture.jpg")
    assert worker.fire_now(2) == "ok"
    worker.read_events()
    assert camera.event_reads == 0


def test_a_camera_that_left_usb_and_came_back_is_opened_again_and_its_old_handle_left_alone() -> (
    None
):
    # A tester's ELPH 170 IS (2026-12-09): each first shot after the camera was switched off and on
    # crashed the process through the old handle. Now the shot goes to the camera opened again.
    before = PretendCamera()
    after = PretendCamera()
    cameras = iter([before, after])
    camera_worker = CameraWorker(lambda: next(cameras))
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
        before.on_its_port = False
        assert camera_worker.fire(2, deadline_s=1.0) == "ok"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)
    assert (before.triggers, after.triggers) == (1, 1)
    assert not before.used_after_it_left
    assert not before.closed


def test_a_camera_found_or_gone_between_shots_is_told(monkeypatch: pytest.MonkeyPatch) -> None:
    # 0.3.0: switched off, asleep or unplugged, a camera leaves USB; the page hears so at once.
    told = ToldNews()
    camera = PretendCamera()
    worker = CameraWorker(lambda: camera if camera.on_its_port else None, told)
    worker.look_if_due()
    assert told.models == ["a camera"]
    camera.on_its_port = False
    worker.last_look = -LOOK_INTERVAL_S
    worker.look_if_due()
    assert told.models == ["a camera", None]
    assert worker.camera is None
    assert not camera.used_after_it_left


def test_the_camera_is_not_checked_in_the_window_after_a_shot() -> None:
    camera = PretendCamera()
    worker = CameraWorker(lambda: camera)
    assert worker.fire_now(1) == "ok"
    camera.on_its_port = False
    worker.last_look = -LOOK_INTERVAL_S
    worker.look_if_due()
    assert worker.camera is camera


class BrokenLook(PretendCamera):
    """A camera whose check between shots raises an error nobody expected, once."""

    def __init__(self) -> None:
        super().__init__()
        self.looks = 0

    def still_there(self) -> bool:
        self.looks += 1
        if self.looks == 1:
            raise RuntimeError("an error nobody expected")
        return True


def test_an_error_between_shots_is_reported_and_the_next_shot_still_fires(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("layer_intervalometer_usb.camera_worker.LOOK_INTERVAL_S", 0.0)
    broken = BrokenLook()
    reported: list[Fault] = []
    camera_worker = CameraWorker(lambda: broken, report_fault=reported.append)
    thread = running(camera_worker)
    try:
        deadline = time.monotonic() + 2.0
        while not reported and time.monotonic() < deadline:
            time.sleep(0.02)
        assert [fault.place for fault in reported] == ["looking after the camera between shots"]
        assert reported[0].name == "RuntimeError"
        assert reported[0].trace is not None and "an error nobody expected" in reported[0].trace
        assert thread.is_alive()
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_an_error_while_firing_is_that_shots_answer_and_a_fault() -> None:
    class BrokenTrigger(PretendCamera):
        def trigger(self) -> str | None:
            raise RuntimeError("an error nobody expected")

    reported: list[Fault] = []
    camera_worker = CameraWorker(BrokenTrigger, report_fault=reported.append)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(4, deadline_s=1.0) == "error-RuntimeError"
        assert [fault.place for fault in reported] == ["firing shot 4"]
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_refused_shot_is_its_miss_and_not_a_fault() -> None:
    failing = PretendCamera(trigger_fails_with="gphoto2-7")
    reported: list[Fault] = []
    camera_worker = CameraWorker(lambda: failing, report_fault=reported.append)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(3, deadline_s=1.0) == "error-gphoto2-7"
        assert reported == []
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def wait_until(condition: Callable[[], bool], seconds: float = 2.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.02)


def test_a_file_kept_in_the_camera_memory_marks_it_as_having_no_card() -> None:
    # A 1000D with no card, on Katana, 2026-12-11: `//capt0000.cr2` instead of a card's folder.
    camera = PretendCamera()
    told = ToldNews()
    camera_worker = CameraWorker(lambda: camera, told, pictures=None)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
        camera.files_to_add.extend(["//capt0000.cr2", "//capt0001.jpg"])
        wait_until(lambda: told.cards == [True])
        assert told.cards == [True]
        assert camera_worker.fire(2, deadline_s=1.0) == "no-card"
        assert camera.triggers == 2, "the camera is still fired, so a card put back is seen"
        assert camera.fetched == [], "no thumbnail is asked of a file in the camera's memory"
        camera.files_to_add.append("/store_00020001/DCIM/100CANON/_MG_4942.JPG")
        wait_until(lambda: told.cards == [True, False])
        assert told.cards == [True, False]
        assert camera_worker.fire(3, deadline_s=1.0) == "ok"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_camera_that_saves_where_the_trigger_says_is_answered_at_once() -> None:
    class SavesInMemory(PretendCamera):
        def trigger(self) -> str | None:
            super().trigger()
            return "/capt0000.jpg"

    told = ToldNews()
    camera_worker = CameraWorker(SavesInMemory, told)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "no-card"
        assert told.cards == [True]
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_the_files_of_a_card_never_mark_it_as_missing() -> None:
    camera = PretendCamera()
    told = ToldNews()
    camera_worker = CameraWorker(lambda: camera, told)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
        camera.files_to_add.append("/store_00020001/DCIM/100CANON/_MG_4808.CR2")
        wait_until(lambda: camera.files_to_add == [])
        time.sleep(0.1)
        assert told.cards == []
        assert camera_worker.fire(2, deadline_s=1.0) == "ok"
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


class ChdkCamera(PretendCamera):
    """A camera on libgphoto2's CHDK driver as a tester's ELPH 170 IS behaves (2026-12-13): the
    trigger names the saved file, and only the first file read after opening succeeds; every
    later one is gphoto2-108, the captured file missing from libgphoto2's list."""

    def __init__(self) -> None:
        super().__init__(chdk=True)
        self.picture_number = 1431

    def trigger(self) -> str | None:
        super().trigger()
        self.picture_number += 1
        return f"/DCIM/120___01/IMG_{self.picture_number}.JPG"

    def fetch(self, camera_path: str, whole: bool) -> bytes:
        if self.fetched:
            self.fetched.append((camera_path, whole))
            raise CameraError("gphoto2-108")
        return super().fetch(camera_path, whole)


def test_a_chdk_camera_is_asked_for_no_pictures_and_says_so(tmp_path: Path) -> None:
    camera = ChdkCamera()
    told = ToldNews()
    camera_worker = CameraWorker(lambda: camera, told, PictureShelf(tmp_path))
    thread = running(camera_worker)
    try:
        assert [camera_worker.fire(shot, deadline_s=1.0) for shot in (1, 2, 3)] == ["ok"] * 3
        assert told.pictures_words == ["chdk-no-pictures"]
        assert camera_worker.fetch_picture(deadline_s=1.0) == "chdk-no-pictures"
        assert camera.fetched == [], "no small picture nor whole one is read off a CHDK camera"
        assert not (tmp_path / "thumbnail.jpg").exists()
    finally:
        camera_worker.stop()
        thread.join(timeout=2)


def test_a_camera_off_the_chdk_driver_is_said_to_send_pictures() -> None:
    camera = PretendCamera()
    told = ToldNews()
    camera_worker = CameraWorker(lambda: camera, told)
    thread = running(camera_worker)
    try:
        assert camera_worker.fire(1, deadline_s=1.0) == "ok"
        assert told.pictures_words == ["yes"]
    finally:
        camera_worker.stop()
        thread.join(timeout=2)
