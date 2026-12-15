# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which program streams a busy webcam, and where its pictures can be had (since 0.7.0).

When the kernel answers EBUSY, another program streams the webcam: only one may, and it keeps
streaming (measured on a U1, 2026-12-14). Never fought for: the program holding the webcam is
found by the open files under `/proc` (read only), and when it is one we know, its own snapshot
is used, the same picture at no cost to the camera:

- **Camera HW Accel** (Bespok3d, U1): `capture-v4l2-jpeg-mpp --device /dev/video18`, its USB
  camera served at `/webcam2/snapshot.jpg` through the printer's web server (12 to 25 ms on The
  Engineer).
- **ustreamer** (crowsnest, most other Klipper printers): `ustreamer.bin -d /dev/video0 -p 8080
  --host 127.0.0.1`, its snapshot at `/snapshot` on its own port (the Ender 2 Pro). Its picture
  is the stream's size, which crowsnest sets (640 x 480 there), not the camera's best.

Camera Controls (Bespok3d) holds the webcam open too, beside HW Accel's capture, to set its
controls; the program we know is preferred. Any other program is named, and the page asks for its
snapshot address to be chosen. Since 0.7.3 the program found is remembered with its process,
and while that process still holds the webcam the next shot goes straight to its snapshot, without
opening the webcam to be told it is busy (`still_holds`). A process this service may not read
(not running as root) is left out; the webcam then reads as busy with an unknown program.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROC_DIRECTORY = Path("/proc")
WEB_ROOT = "http://127.0.0.1"
HW_ACCEL_CAPTURE = "capture-v4l2-jpeg-mpp"
HW_ACCEL_SNAPSHOT = "/webcam2/snapshot.jpg"
USTREAMER = "ustreamer"
USTREAMER_DEFAULT_PORT = "8080"
USTREAMER_SNAPSHOT = "/snapshot"
ANY_ADDRESS = "0.0.0.0"  # noqa: S104  a listening address read off a command line, never bound
LOOPBACK = "127.0.0.1"


@dataclass(frozen=True)
class WebcamOwner:
    """The program streaming a webcam, and its snapshot address when it is one we know."""

    program: str
    snapshot_url: str | None
    # The process, so a later shot can check it still holds the webcam (0.7.3); not reported.
    pid: int | None = None

    def as_report(self) -> dict[str, str | None]:
        return {"program": self.program, "snapshot_url": self.snapshot_url}


def same_file(first_path: str, second_path: str) -> bool:
    """Whether two paths name the same device: a by-id link and `/dev/video0` do."""
    return os.path.realpath(first_path) == os.path.realpath(second_path)


def option_value(words: list[str], names: tuple[str, ...]) -> str | None:
    """The value of `--name value`, `--name=value` or `-n value`, the first given."""
    for place, word in enumerate(words):
        name, equals, joined_value = word.partition("=")
        if name not in names:
            continue
        if equals:
            return joined_value
        if place + 1 < len(words):
            return words[place + 1]
    return None


def hw_accel_url(words: list[str], node: str) -> str | None:
    device = option_value(words, ("--device",))
    return f"{WEB_ROOT}{HW_ACCEL_SNAPSHOT}" if device and same_file(device, node) else None


def ustreamer_url(words: list[str], node: str) -> str | None:
    device = option_value(words, ("-d", "--device"))
    if not device or not same_file(device, node):
        return None
    port = option_value(words, ("-p", "--port")) or USTREAMER_DEFAULT_PORT
    host = option_value(words, ("-s", "--host")) or LOOPBACK
    reachable_host = LOOPBACK if host == ANY_ADDRESS else host
    return f"http://{reachable_host}:{port}{USTREAMER_SNAPSHOT}"


def program_name(words: list[str]) -> str:
    """The program's own name; for a script run by Python, the script's."""
    if not words:
        return "a program"
    program = os.path.basename(words[0])
    if program.startswith("python") and len(words) > 1:
        return os.path.basename(words[1])
    return program


def known_snapshot_url(words: list[str], node: str) -> str | None:
    """Where a program we know serves this webcam's picture; None for any other."""
    program = program_name(words)
    if program == HW_ACCEL_CAPTURE:
        return hw_accel_url(words, node)
    if program.startswith(USTREAMER):
        return ustreamer_url(words, node)
    return None


def command_words(process_folder: Path) -> list[str]:
    try:
        raw = (process_folder / "cmdline").read_bytes()
    except OSError:
        return []
    return [word.decode("utf-8", errors="replace") for word in raw.split(b"\0") if word]


def holds(process_folder: Path, node: str) -> bool:
    """Whether the process has the node open, read off its open files."""
    try:
        open_files = list((process_folder / "fd").iterdir())
    except OSError:
        return False
    return any(same_file(str(open_file), node) for open_file in open_files)


def webcam_owner(node: str, proc_directory: Path = PROC_DIRECTORY) -> WebcamOwner | None:
    """The program streaming the webcam, or None when no holder can be seen.

    Several may hold it open: Camera Controls keeps it open beside Camera HW Accel's capture, to
    set its controls. One we know the snapshot of is preferred; otherwise the first seen.
    """
    owners = [owner_of(pid, words, node) for pid, words in holders_of(node, proc_directory)]
    known = [owner for owner in owners if owner.snapshot_url is not None]
    preferred = known or owners
    return preferred[0] if preferred else None


def owner_of(pid: int, words: list[str], node: str) -> WebcamOwner:
    return WebcamOwner(program_name(words), known_snapshot_url(words, node), pid)


def still_holds(owner: WebcamOwner, node: str, proc_directory: Path = PROC_DIRECTORY) -> bool:
    """Whether the owner found before still has the webcam open: its open files, read only."""
    return owner.pid is not None and holds(proc_directory / str(owner.pid), node)


def holders_of(node: str, proc_directory: Path) -> list[tuple[int, list[str]]]:
    """The processes holding the node open, by pid and command line, this service left out."""
    own_pid = str(os.getpid())
    try:
        processes = [folder for folder in proc_directory.iterdir() if folder.name.isdigit()]
    except OSError:
        return []
    return [
        (int(folder.name), command_words(folder))
        for folder in processes
        if folder.name != own_pid and holds(folder, node)
    ]
