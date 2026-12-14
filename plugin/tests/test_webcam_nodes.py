# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding a webcam by its driver, never by its number (0.7.0)."""

from __future__ import annotations

from pathlib import Path

from layer_intervalometer.webcam_nodes import is_webcam, webcam_nodes


def video_folder(sysfs: Path, name: str, driver: str, index: str, label: str) -> None:
    """One video node as sysfs shows it: its driver link, its index and its name."""
    drivers = sysfs.parent / "drivers"
    (drivers / driver).mkdir(parents=True, exist_ok=True)
    folder = sysfs / name
    (folder / "device").mkdir(parents=True)
    (folder / "device" / "driver").symlink_to(drivers / driver)
    (folder / "index").write_text(f"{index}\n", encoding="utf-8")
    (folder / "name").write_text(f"{label}\n", encoding="utf-8")


def the_engineer(tmp_path: Path) -> Path:
    """The Engineer with the C920 plugged in, 2026-12-14: the ISP's nodes, then the webcam's two."""
    sysfs = tmp_path / "video4linux"
    video_folder(sysfs, "video11", "rkisp_v6", "0", "rkisp_mainpath")
    video_folder(sysfs, "video2", "rkcif", "0", "stream_cif_mipi_id2")
    video_folder(sysfs, "video19", "uvcvideo", "1", "HD Pro Webcam C920")
    video_folder(sysfs, "video18", "uvcvideo", "0", "HD Pro Webcam C920")
    return sysfs


def test_only_a_webcams_picture_node_is_a_webcam(tmp_path: Path) -> None:
    sysfs = the_engineer(tmp_path)
    assert [node.as_report() for node in webcam_nodes(sysfs)] == [
        {"node": "/dev/video18", "name": "HD Pro Webcam C920"}
    ]
    assert is_webcam("/dev/video18", sysfs)
    assert not is_webcam("/dev/video19", sysfs), "the metadata node is never opened"
    assert not is_webcam("/dev/video11", sysfs), "the printer's own camera pipeline never is"


def test_webcams_are_listed_lowest_number_first(tmp_path: Path) -> None:
    # The Ender 2 Pro's C270 was video0; a second webcam takes a higher number.
    sysfs = tmp_path / "video4linux"
    video_folder(sysfs, "video10", "uvcvideo", "0", "Second")
    video_folder(sysfs, "video0", "uvcvideo", "0", "UVC Camera (046d:0825)")
    assert [node.node for node in webcam_nodes(sysfs)] == ["/dev/video0", "/dev/video10"]


def test_no_sysfs_is_no_webcam(tmp_path: Path) -> None:
    assert webcam_nodes(tmp_path / "missing") == []
