# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam's pictures, kept on the printer, a folder per print (since 0.7.0).

A camera with a card keeps its own pictures; a webcam has nowhere but the printer. So each picture
is written into the plugin's own data folder, `webcam/`, in a folder named for what it belongs
to: a print (its start, then its file's name: `2026-12-14-0103-cube`), the test shots
(`test-shots`), or the free-running timer on a day (`timer-2026-12-14`). Inside, the pictures are
numbered in the order taken, `00001.jpg` up, so any tool puts them in order, the video tool on his
site included.

A picture is not written when the disk would be left with less than `FREE_SPACE_FLOOR_BYTES`: the
printer needs its disk more than a timelapse does, and the shot counts as missed (`disk-full`).
A 1080p picture is about 300 KB, so a 450-layer print is about 140 MB (The Engineer, 2026-12-14).

The page lists the folders, offers each as a zip and deletes one when asked. The zip is written as
it is sent, stored rather than compressed (JPEGs do not shrink), so it needs no room of its own.
Since 0.7.3 a folder's pictures are also listed by name and read one at a time, for the page's
"Make the video", which hands them to the video tool's tab. A folder is only ever named from the
list and a picture from its folder's, each checked against it, never a path from the request.
Since 0.7.3 the page also shows the disk left beside them, and can clear every folder at once.
"""

from __future__ import annotations

import re
import shutil
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

FREE_SPACE_FLOOR_BYTES = 200 * 1024 * 1024
TEST_SHOTS_FOLDER = "test-shots"
TIMER_FOLDER_PREFIX = "timer-"
PICTURE_SUFFIX = ".jpg"
PARTIAL_SUFFIX = ".part"
FOLDER_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
UNSAFE_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")
NAME_STEM_CHARACTERS = 60


class DiskFullError(Exception):
    """Writing the picture would leave the disk below the floor."""


@dataclass(frozen=True)
class KeptPicture:
    """The latest picture written: where, from which shot, and when."""

    folder: str
    file_name: str
    shot: int
    at: float

    def as_report(self) -> dict[str, Any]:
        return {"folder": self.folder, "file": self.file_name, "shot": self.shot, "at": self.at}


def print_folder_name(filename: str, started_at: float) -> str:
    """A print's folder: when it started, in the printer's time, then its file's name."""
    stem = Path(filename).stem
    safe_stem = UNSAFE_CHARACTERS.sub("-", stem).strip("-.")[:NAME_STEM_CHARACTERS] or "print"
    return f"{time.strftime('%Y-%m-%d-%H%M', time.localtime(started_at))}-{safe_stem}"


def timer_folder_name(now: float) -> str:
    return f"{TIMER_FOLDER_PREFIX}{time.strftime('%Y-%m-%d', time.localtime(now))}"


def pictures_in(folder: Path) -> list[Path]:
    try:
        return sorted(path for path in folder.iterdir() if path.suffix == PICTURE_SUFFIX)
    except OSError:
        return []


class WebcamPictures:
    """The folder the webcam's pictures are kept in, and the latest one written."""

    def __init__(self, base: Path | None, free_space_floor: int = FREE_SPACE_FLOOR_BYTES) -> None:
        self.base = base
        self.free_space_floor = free_space_floor
        self.latest: KeptPicture | None = None
        # The folders as last listed; read again after a picture is kept or a folder deleted,
        # never every time the page asks (a print folder holds hundreds of pictures).
        self.listed: list[dict[str, Any]] | None = None

    def keep(self, folder_name: str, shot_number: int, picture: bytes) -> KeptPicture:
        """Write the picture as the folder's next; raises DiskFullError or OSError."""
        if self.base is None:
            raise OSError("no folder for the webcam's pictures was given")
        folder = self.base / folder_name
        folder.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(folder).free - len(picture) < self.free_space_floor:
            raise DiskFullError
        file_name = f"{len(pictures_in(folder)) + 1:05d}{PICTURE_SUFFIX}"
        partial_file = folder / f".{file_name}{PARTIAL_SUFFIX}"
        partial_file.write_bytes(picture)
        partial_file.replace(folder / file_name)
        self.listed = None
        self.latest = KeptPicture(folder_name, file_name, shot_number, time.time())
        return self.latest

    def latest_bytes(self) -> bytes | None:
        latest = self.latest
        if latest is None or self.base is None:
            return None
        try:
            return (self.base / latest.folder / latest.file_name).read_bytes()
        except OSError:
            return None

    def folders(self) -> list[dict[str, Any]]:
        """Every folder kept, newest first: its name, how many pictures, their bytes."""
        if self.listed is None:
            self.listed = self.folders_on_disk()
        return list(self.listed)

    def folders_on_disk(self) -> list[dict[str, Any]]:
        if self.base is None:
            return []
        try:
            folders = [path for path in self.base.iterdir() if path.is_dir()]
        except OSError:
            return []
        reports = [folder_report(folder) for folder in folders if FOLDER_NAME.match(folder.name)]
        return sorted(reports, key=lambda report: report["newest_at"], reverse=True)

    def kept_folder(self, folder_name: str) -> Path | None:
        """The folder of that name, when it is one of those listed; None for anything else."""
        listed = {report["folder"] for report in self.folders()}
        if self.base is None or folder_name not in listed:
            return None
        return self.base / folder_name

    def delete(self, folder_name: str) -> bool:
        folder = self.kept_folder(folder_name)
        if folder is None:
            return False
        shutil.rmtree(folder)
        self.listed = None
        if self.latest is not None and self.latest.folder == folder_name:
            self.latest = None
        return True

    def picture_names(self, folder_name: str) -> list[str] | None:
        """The folder's pictures by file name, in the order taken; None for a folder not listed."""
        folder = self.kept_folder(folder_name)
        if folder is None:
            return None
        return [picture.name for picture in pictures_in(folder)]

    def picture_bytes(self, folder_name: str, file_name: str) -> bytes | None:
        """One picture, named as `picture_names` names it; None for anything else."""
        folder = self.kept_folder(folder_name)
        if folder is None:
            return None
        picture = folder / file_name
        if picture not in pictures_in(folder):
            return None
        try:
            return picture.read_bytes()
        except OSError:
            return None

    def delete_all(self) -> int:
        """Delete every folder listed; how many were deleted."""
        folder_names = [report["folder"] for report in self.folders()]
        deleted = [folder_name for folder_name in folder_names if self.delete(folder_name)]
        return len(deleted)

    def free_bytes(self) -> int | None:
        """The disk left where the pictures are kept; None when that cannot be read."""
        if self.base is None:
            return None
        try:
            return shutil.disk_usage(nearest_existing(self.base)).free
        except OSError:
            return None

    def write_zip(self, folder_name: str, stream: BinaryIO) -> bool:
        """The folder's pictures as a zip, written to the stream as it goes."""
        folder = self.kept_folder(folder_name)
        if folder is None:
            return False
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
            for picture in pictures_in(folder):
                archive.write(picture, f"{folder_name}/{picture.name}")
        return True


def nearest_existing(path: Path) -> Path:
    """The folder itself, or before the first picture is kept, the nearest one above it."""
    return next(candidate for candidate in (path, *path.parents) if candidate.exists())


def folder_report(folder: Path) -> dict[str, Any]:
    pictures = pictures_in(folder)
    sizes = [picture.stat().st_size for picture in pictures]
    newest_at = max((picture.stat().st_mtime for picture in pictures), default=0.0)
    return {
        "folder": folder.name,
        "pictures": len(pictures),
        "bytes": sum(sizes),
        "newest_at": newest_at or folder.stat().st_mtime,
    }
