# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam's pictures on the printer: a folder per print, the floor, the zip (0.7.0)."""

from __future__ import annotations

import io
import time
import zipfile
from pathlib import Path

import pytest
from layer_intervalometer.webcam_pictures import (
    DiskFullError,
    WebcamPictures,
    print_folder_name,
    timer_folder_name,
)

PICTURE = b"\xff\xd8a picture\xff\xd9"


def test_pictures_are_numbered_in_the_order_taken(tmp_path: Path) -> None:
    pictures = WebcamPictures(tmp_path, free_space_floor=0)
    first = pictures.keep("test-shots", 1, PICTURE)
    second = pictures.keep("test-shots", 2, PICTURE)
    assert (first.file_name, second.file_name) == ("00001.jpg", "00002.jpg")
    assert pictures.latest == second
    assert pictures.latest_bytes() == PICTURE
    assert not list((tmp_path / "test-shots").glob(".*")), "no partial file is left"


def test_a_print_folder_is_named_for_its_start_and_its_file() -> None:
    started_at = time.mktime((2026, 12, 14, 1, 3, 0, 0, 0, -1))
    assert print_folder_name("prints/Cube 20mm (v2).gcode", started_at) == (
        "2026-12-14-0103-Cube-20mm-v2"
    )
    assert print_folder_name("../../..", started_at) == "2026-12-14-0103-print"
    assert timer_folder_name(started_at) == "timer-2026-12-14"


def test_a_picture_is_not_kept_below_the_disk_floor(tmp_path: Path) -> None:
    pictures = WebcamPictures(tmp_path, free_space_floor=10**18)
    with pytest.raises(DiskFullError):
        pictures.keep("test-shots", 1, PICTURE)


def test_the_folders_are_listed_and_read_again_after_a_change(tmp_path: Path) -> None:
    pictures = WebcamPictures(tmp_path, free_space_floor=0)
    pictures.keep("2026-12-14-0103-cube", 1, PICTURE)
    pictures.keep("2026-12-14-0103-cube", 2, PICTURE)
    listed = pictures.folders()
    assert [(folder["folder"], folder["pictures"]) for folder in listed] == [
        ("2026-12-14-0103-cube", 2)
    ]
    assert listed[0]["bytes"] == 2 * len(PICTURE)
    pictures.keep("test-shots", 3, PICTURE)
    assert {folder["folder"] for folder in pictures.folders()} == {
        "2026-12-14-0103-cube",
        "test-shots",
    }


def test_only_a_listed_folder_is_deleted_or_zipped(tmp_path: Path) -> None:
    kept = tmp_path / "webcam"
    pictures = WebcamPictures(kept, free_space_floor=0)
    pictures.keep("test-shots", 1, PICTURE)
    (tmp_path / "outside").mkdir()
    for asked in ("../outside", "/etc", "", ".", "test-shots/.."):
        assert not pictures.delete(asked), asked
        assert not pictures.write_zip(asked, io.BytesIO()), asked
    assert (tmp_path / "outside").is_dir()


def test_a_folder_is_zipped_with_its_pictures_in_order(tmp_path: Path) -> None:
    pictures = WebcamPictures(tmp_path, free_space_floor=0)
    for shot in (1, 2, 3):
        pictures.keep("test-shots", shot, PICTURE)
    archive_bytes = io.BytesIO()
    assert pictures.write_zip("test-shots", archive_bytes)
    with zipfile.ZipFile(io.BytesIO(archive_bytes.getvalue())) as archive:
        assert archive.namelist() == [
            "test-shots/00001.jpg",
            "test-shots/00002.jpg",
            "test-shots/00003.jpg",
        ]


def test_a_deleted_folder_is_gone_and_no_longer_the_latest(tmp_path: Path) -> None:
    pictures = WebcamPictures(tmp_path, free_space_floor=0)
    pictures.keep("test-shots", 1, PICTURE)
    assert pictures.delete("test-shots")
    assert not (tmp_path / "test-shots").exists()
    assert pictures.latest is None
    assert pictures.folders() == []


def test_with_no_folder_given_nothing_is_kept(tmp_path: Path) -> None:
    pictures = WebcamPictures(None)
    with pytest.raises(OSError, match="no folder"):
        pictures.keep("test-shots", 1, PICTURE)
    assert pictures.folders() == []


def test_every_folder_is_deleted_at_once_and_the_latest_with_them(tmp_path: Path) -> None:
    # 0.7.3: Clear all, as each folder's Delete does, for every folder listed.
    pictures = WebcamPictures(tmp_path / "webcam", free_space_floor=0)
    pictures.keep("test-shots", 1, PICTURE)
    pictures.keep("2026-12-14-0103-cube", 2, PICTURE)
    (tmp_path / "webcam" / ".not-a-folder-of-ours").mkdir()
    assert pictures.delete_all() == 2
    assert pictures.folders() == []
    assert pictures.latest is None
    assert (tmp_path / "webcam" / ".not-a-folder-of-ours").exists()
    assert pictures.delete_all() == 0


def test_the_disk_left_is_read_even_before_the_first_picture(tmp_path: Path) -> None:
    # 0.7.3: the page shows it beside the folders; the folder itself appears with the first one.
    pictures = WebcamPictures(tmp_path / "webcam" / "not-yet", free_space_floor=0)
    free = pictures.free_bytes()
    assert isinstance(free, int) and free > 0
    assert WebcamPictures(None).free_bytes() is None
