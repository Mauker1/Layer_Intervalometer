# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The two commands a person runs on the printer: their arguments, the question, the outcome."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from pathlib import Path

from install_steps import InstallRequest, install
from refusal import InstallRefusedError
from system_commands import CommandRunner, PrinterCommands
from uninstall_steps import UninstallRequest, uninstall

# The unpacked tarball: manifest.json, files/ and standalone/, this file inside the last.
SOURCE_ROOT = Path(__file__).resolve().parent.parent
PRINTER_ROOT = Path("/")
WRITE_LAYER_QUESTION = (
    "This U1 keeps changes to its system files only while its write layer is on (/oem/.debug).\n"
    "The service needs it to start at boot, and the web page needs one line added to nginx.\n"
    "Turning it on keeps your saved Wi-Fi in /userdata first. A firmware update turns it off\n"
    "again; run this installer once more after one.\n"
    "Turn the write layer on now? [y/N] "
)
PARK_QUESTION = (
    "The park macro moves the print head out of the camera's way for each picture, when the\n"
    "plugin's page asks for it. It is added to printer.cfg, and Klipper restarts once to load it\n"
    "(not while a print runs). It also needs one line in your slicer; the page says which.\n"
    "Install the park macro? [Y/n] "
)
USB_QUESTION = (
    "The USB camera companion fires a camera plugged into the printer's USB, with no box or\n"
    "beside one. It runs as a service of its own, with gphoto2 in its own environment.\n"
    "Install the USB camera companion? [Y/n] "
)
YES_ANSWERS = ("y", "yes")
NO_ANSWERS = ("n", "no")


def run_install(arguments: list[str], runner: CommandRunner | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install Layer Intervalometer without Bespok3d.")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Turn a U1's write layer on, and add the park macro and the USB camera companion.",
    )
    park = parser.add_mutually_exclusive_group()
    park.add_argument("--park", action="store_true", help="Add the park macro unasked.")
    park.add_argument("--no-park", action="store_true", help="Leave the park macro out.")
    usb = parser.add_mutually_exclusive_group()
    usb.add_argument("--usb", action="store_true", help="Add the USB camera companion unasked.")
    usb.add_argument("--no-usb", action="store_true", help="Leave the USB camera companion out.")
    parser.add_argument("--root", type=Path, default=PRINTER_ROOT, help=argparse.SUPPRESS)
    options = parser.parse_args(arguments)
    request = InstallRequest(
        root=options.root,
        source_root=SOURCE_ROOT,
        runner=runner or PrinterCommands(),
        approve_write_layer=write_layer_approval(options.yes),
        report=print,
        approve_park=asked_approval(PARK_QUESTION, options.yes or options.park, options.no_park),
        approve_usb=asked_approval(USB_QUESTION, options.yes or options.usb, options.no_usb),
    )
    return outcome_of(options.root, lambda: install(request))


def run_uninstall(arguments: list[str], runner: CommandRunner | None = None) -> int:
    parser = argparse.ArgumentParser(description="Uninstall Layer Intervalometer.")
    parser.add_argument(
        "--remove-data", action="store_true", help="Also remove the settings and the shot record."
    )
    parser.add_argument("--root", type=Path, default=PRINTER_ROOT, help=argparse.SUPPRESS)
    options = parser.parse_args(arguments)
    request = UninstallRequest(
        root=options.root,
        runner=runner or PrinterCommands(),
        remove_data=options.remove_data,
        report=print,
    )
    return outcome_of(options.root, lambda: uninstall(request))


def outcome_of(root: Path, work: Callable[[], None]) -> int:
    if root == PRINTER_ROOT and os.geteuid() != 0:
        print("Run this as root (on a Raspberry Pi and the like, with sudo).", file=sys.stderr)
        return 2
    try:
        work()
    except InstallRefusedError as refusal:
        print(f"Stopped: {refusal}", file=sys.stderr)
        return 1
    return 0


def write_layer_approval(assume_yes: bool) -> Callable[[], bool]:
    def approve_write_layer() -> bool:
        if assume_yes:
            return True
        if not sys.stdin.isatty():
            return False
        return input(WRITE_LAYER_QUESTION).strip().lower() in YES_ANSWERS

    return approve_write_layer


def asked_approval(question: str, assume_yes: bool, assume_no: bool) -> Callable[[], bool]:
    """Yes by default when a person is asked; left out when nobody is there to answer. The park
    macro's question, and since 0.4.2 the USB camera companion's."""

    def approve() -> bool:
        if assume_no:
            return False
        if assume_yes:
            return True
        if not sys.stdin.isatty():
            return False
        return input(question).strip().lower() not in NO_ANSWERS

    return approve
