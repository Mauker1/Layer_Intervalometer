# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The latest picture, kept for Layer Intervalometer's page (since 0.3.0, his call 2026-12-10)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from layer_intervalometer_usb.camera import CameraError
from layer_intervalometer_usb.camera_worker import CameraWorker, FireJob
from layer_intervalometer_usb.latest_picture import PICTURE_DIRECTORY, PictureShelf
from pretend_camera import PretendCamera


def about(shelf: PictureShelf) -> dict[str, dict[str, object]]:
    kept: dict[str, dict[str, object]] = json.loads(
        (shelf.directory / "latest.json").read_text(encoding="utf-8")
    )
    return kept


@pytest.fixture
def shelf(tmp_path: Path) -> PictureShelf:
    return PictureShelf(tmp_path / "pictures")


def test_the_folder_is_the_one_the_plugin_reads() -> None:
    assert PICTURE_DIRECTORY == "/tmp/layer-intervalometer-usb-pictures"


def test_a_thumbnail_and_a_picture_are_kept_each_with_its_shot(shelf: PictureShelf) -> None:
    assert shelf.keep_thumbnail(3, "/DCIM/A.JPG", b"\xff\xd8small")
    assert shelf.keep_picture(3, "/DCIM/A.JPG", b"\xff\xd8whole")
    assert (shelf.directory / "thumbnail.jpg").read_bytes() == b"\xff\xd8small"
    assert (shelf.directory / "picture.jpg").read_bytes() == b"\xff\xd8whole"
    assert about(shelf)["thumbnail"]["shot"] == 3
    assert about(shelf)["picture"]["file"] == "/DCIM/A.JPG"
    assert not list(shelf.directory.glob(".*.part"))


def test_what_is_not_a_jpeg_is_not_kept(shelf: PictureShelf) -> None:
    assert not shelf.keep_thumbnail(1, "/DCIM/A.NEF", b"II*\x00tiff")
    assert not (shelf.directory / "thumbnail.jpg").exists()


def test_each_new_files_thumbnail_is_kept_after_its_shot(shelf: PictureShelf) -> None:
    camera = PretendCamera()
    worker = CameraWorker(lambda: camera, pictures=shelf)
    assert worker.fire_now(4) == "ok"
    camera.files_to_add = ["/DCIM/DSC_0004.NEF", "/DCIM/DSC_0004.JPG"]
    worker.read_events()
    worker.read_events()
    assert camera.fetched == [("/DCIM/DSC_0004.NEF", False), ("/DCIM/DSC_0004.JPG", False)]
    assert about(shelf)["thumbnail"] == {
        "shot": 4,
        "file": "/DCIM/DSC_0004.JPG",
        "at": about(shelf)["thumbnail"]["at"],
    }


def test_the_whole_picture_is_the_latest_shots_jpeg(shelf: PictureShelf) -> None:
    camera = PretendCamera()
    worker = CameraWorker(lambda: camera, pictures=shelf)
    worker.look_now()
    assert worker.keep_picture_now() == "no-picture"
    worker.fire_now(5)
    camera.files_to_add = ["/DCIM/DSC_0005.NEF"]
    worker.read_events()
    assert worker.keep_picture_now() == "raw-only"
    camera.files_to_add = ["/DCIM/DSC_0005.JPG"]
    worker.read_events()
    assert worker.keep_picture_now() == "saved"
    assert (shelf.directory / "picture.jpg").read_bytes() == b"\xff\xd8whole of /DCIM/DSC_0005.JPG"


def test_a_thumbnail_that_cannot_be_read_costs_nothing_else(shelf: PictureShelf) -> None:
    class NoThumbnails(PretendCamera):
        def fetch(self, camera_path: str, whole: bool) -> bytes:
            raise CameraError("gphoto2-6")

    camera = NoThumbnails()
    worker = CameraWorker(lambda: camera, pictures=shelf)
    assert worker.fire_now(1) == "ok"
    camera.files_to_add = ["/DCIM/IMG_0001.JPG"]
    worker.read_events()
    assert worker.camera is camera
    assert worker.fire_now(2) == "ok"


def test_a_chdk_pictures_thumbnail_is_kept_once_the_shot_is_answered(shelf: PictureShelf) -> None:
    class ChdkCamera(PretendCamera):
        def trigger(self) -> str | None:
            self.triggers += 1
            return "/DCIM/100CANON/IMG_0007.JPG"

    camera = ChdkCamera()
    worker = CameraWorker(lambda: camera, pictures=shelf)
    job = FireJob(7)
    worker.handle(job)
    assert job.result == "ok"
    assert camera.fetched == [("/DCIM/100CANON/IMG_0007.JPG", False)]
    assert about(shelf)["thumbnail"]["shot"] == 7
