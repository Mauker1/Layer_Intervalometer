# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The USB camera companion, installed beside the plugin the way Bespok3d installs it (0.4.2).

His rule of 2026-12-09: the standalone install walks together with Bespok3d. The companion's code
and its gphoto2 wheel come in the tarball (`usb/`), the same files its `.b3` carries; the wheel is
unpacked into a virtual environment of the companion's own, made with `--without-pip`, so the
printer never runs pip, as under Bespok3d. Its service command is read from its own manifest.

On a Snapmaker U1 only, for now (his call, option a): elsewhere the service would run as the
Klipper user, who cannot open a USB camera without a udev rule. Skipped with a message, never
refused, wherever it does not fit: another kind of printer, a Python or a processor the wheel was
not built for, no wheel in the tarball, or Bespok3d's own copy of the companion. Asked like the
park macro, yes by default.
"""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from boot_files import u1_boot_script_text
from boot_hook import add_boot_hook_for
from code_placement import place_code, remove_path
from install_layout import SNAPMAKER_U1, U1_USERDATA, InstallLayout, on_disk
from refusal import InstallRefusedError
from service_command import read_manifest
from system_commands import CommandRunner, require_success

COMPANION_NAME = "layer-intervalometer-usb"
# Where the companion is in the tarball, and what of it is placed on the printer.
COMPANION_SOURCE = "usb"
COMPANION_ITEMS = ("manifest.json", "files")
WHEELS = "wheels"
BESPOK3D_COMPANION = PurePosixPath(f"/userdata/bespok3d/usr/local/plugins/{COMPANION_NAME}")
VENV_VARIABLE = "$PLUGIN_VENV"
PLUGIN_DIR_VARIABLE = f"$BESPOK3D_PLUGINS/{COMPANION_NAME}"
U1_BOOT_FILE_MODE = 0o755
# A wheel's name: name, version, python tag, ABI tag, platform tag.
WHEEL_NAME_PARTS = 5
# Asked of the printer's own Python: its wheel tag and its processor, as "cp311 aarch64".
PYTHON_FIT_SCRIPT = (
    "import sys, platform; "
    "print('cp%d%d %s' % (sys.version_info[0], sys.version_info[1], platform.machine()))"
)


@dataclass(frozen=True)
class CompanionLayout:
    """Every place the companion's install touches, as paths on the printer."""

    code_dir: PurePosixPath
    venv_dir: PurePosixPath
    log_file: PurePosixPath
    boot_file: PurePosixPath
    pid_file: PurePosixPath


def companion_layout(layout: InstallLayout) -> CompanionLayout | None:
    """Where the companion goes on this printer; None where it is not installed yet."""
    if layout.printer_kind != SNAPMAKER_U1:
        return None
    code_dir = U1_USERDATA / COMPANION_NAME
    return CompanionLayout(
        code_dir=code_dir,
        venv_dir=code_dir / "venv",
        log_file=code_dir / "var" / f"{COMPANION_NAME}.log",
        boot_file=PurePosixPath(f"/etc/init.d/S95{COMPANION_NAME}"),
        pid_file=PurePosixPath(f"/run/{COMPANION_NAME}.pid"),
    )


def shipped_wheel(source: Path) -> Path | None:
    wheels = sorted((source / WHEELS).glob("*.whl")) if (source / WHEELS).is_dir() else []
    return wheels[0] if wheels else None


def wheel_fits(wheel: Path, python_fit: str) -> bool:
    """`name-version-cp311-cp311-manylinux_2_28_aarch64.whl` against "cp311 aarch64"."""
    tags = wheel.stem.split("-")
    python_tag, machine = (python_fit.split() + ["", ""])[:2]
    if len(tags) < WHEEL_NAME_PARTS or not machine:
        return False
    return tags[2] == python_tag and tags[4].endswith(machine)


def why_not_here(
    root: Path, source: Path, layout: InstallLayout, runner: CommandRunner
) -> str | None:
    """Why the companion is not installed on this printer, or None when it can be."""
    return why_not_this_printer(root, layout) or why_not_this_wheel(source, runner)


def why_not_this_printer(root: Path, layout: InstallLayout) -> str | None:
    if companion_layout(layout) is None:
        return "it is installed on a Snapmaker U1 only, for now"
    if on_disk(root, BESPOK3D_COMPANION).exists():
        return "Bespok3d has it installed already"
    return None


def why_not_this_wheel(source: Path, runner: CommandRunner) -> str | None:
    wheel = shipped_wheel(source)
    if wheel is None:
        return "this download has no gphoto2 wheel for it"
    outcome = runner.run(["python3", "-c", PYTHON_FIT_SCRIPT])
    if not outcome.succeeded or not wheel_fits(wheel, outcome.output.strip()):
        return f"its gphoto2 wheel ({wheel.name}) is not for this printer's Python"
    return None


def venv_site_packages(venv_dir: PurePosixPath, wheel: Path) -> PurePosixPath:
    """`lib/python3.11/site-packages` for a cp311 wheel."""
    python_tag = wheel.stem.split("-")[2]
    return venv_dir / "lib" / f"python{python_tag[2]}.{python_tag[3:]}" / "site-packages"


def companion_service_words(manifest_file: Path, companion: CompanionLayout) -> list[str]:
    service = read_manifest(manifest_file)["install"]["service"][0]
    words = [str(service["command"]), *(str(argument) for argument in service["args"])]
    placed = [
        word.replace(VENV_VARIABLE, str(companion.venv_dir)).replace(
            PLUGIN_DIR_VARIABLE, str(companion.code_dir)
        )
        for word in words
    ]
    unknown = [word for word in placed if "$" in word]
    if unknown:
        raise InstallRefusedError(
            f"The companion's manifest names {unknown[0]}, which this installer does not know how "
            "to place. The installer is older than the companion."
        )
    return placed


def place_companion(
    root: Path, source: Path, companion: CompanionLayout, runner: CommandRunner
) -> None:
    """Its code, its venv with the wheel unpacked into it, its log and its boot file."""
    place_code(source, on_disk(root, companion.code_dir), COMPANION_ITEMS)
    venv = on_disk(root, companion.venv_dir)
    remove_path(venv)
    made = runner.run(["python3", "-m", "venv", "--without-pip", str(companion.venv_dir)])
    require_success(made, "The companion's virtual environment could not be made")
    wheel = shipped_wheel(source)
    assert wheel is not None  # why_not_here found it before anything changed
    site_packages = on_disk(root, venv_site_packages(companion.venv_dir, wheel))
    site_packages.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel) as unpacked:
        unpacked.extractall(site_packages)
    log_file = on_disk(root, companion.log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.touch()
    words = companion_service_words(source / "manifest.json", companion)
    boot_file = on_disk(root, companion.boot_file)
    boot_file.write_text(
        u1_boot_script_text(str(companion.pid_file), str(companion.log_file), words),
        encoding="utf-8",
    )
    boot_file.chmod(U1_BOOT_FILE_MODE)


def install_companion(
    root: Path, source: Path, layout: InstallLayout, runner: CommandRunner
) -> str:
    """Stop a companion that runs, place it anew, start it at boot and now."""
    companion = companion_layout(layout)
    assert companion is not None  # why_not_here said it can be installed
    stop_companion(root, companion, runner)
    place_companion(root, source, companion, runner)
    add_boot_hook_for(root, layout, companion.boot_file)
    started = runner.run([str(companion.boot_file), "start"])
    require_success(started, "The USB camera companion did not start")
    return "The USB camera companion is installed and running: plug a camera into the USB."


def stop_companion(root: Path, companion: CompanionLayout, runner: CommandRunner) -> None:
    if not on_disk(root, companion.boot_file).exists():
        return
    stopped = runner.run([str(companion.boot_file), "stop"])
    require_success(stopped, "The running USB camera companion did not stop")


def uninstall_companion(root: Path, layout: InstallLayout, runner: CommandRunner) -> bool:
    """Stop it and take it all away, its venv and its log with it. False when it was not there."""
    companion = companion_layout(layout)
    if companion is None:
        return False
    boot_file = on_disk(root, companion.boot_file)
    code_dir = on_disk(root, companion.code_dir)
    if not boot_file.exists() and not code_dir.exists():
        return False
    stop_companion(root, companion, runner)
    remove_path(boot_file)
    remove_path(code_dir)
    return True
