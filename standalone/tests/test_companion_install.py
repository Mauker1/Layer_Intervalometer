# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The USB camera companion through the standalone install (0.4.2), on a pretend U1 and host.

The wheel here is a stand-in made in the test, named as the real one: the installer only unpacks
it. Whether the printer's Python fits it is asked of `python3`, answered by the recording runner
as a stock U1 answered on 2026-12-10 (`3.11.8 aarch64`).
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

import pytest
from install_runs import PrinterRun
from printer_stand_ins import RecordingRunner, pretend_klipper_host, pretend_u1, unpacked_tarball

from boot_hook import HOOK_MARK, U1_BOOT_HOOK_SCRIPT
from companion_placement import PYTHON_FIT_SCRIPT
from system_commands import CommandOutcome

WHEEL_NAME = "gphoto2-2.6.4-cp311-cp311-manylinux_2_28_aarch64.whl"
FIT_COMMAND = f"python3 -c {PYTHON_FIT_SCRIPT}"
COMPANION_DIR = "userdata/layer-intervalometer-usb"
COMPANION_BOOT = "etc/init.d/S95layer-intervalometer-usb"
VENV_COMMAND = "python3 -m venv --without-pip /userdata/layer-intervalometer-usb/venv"


def with_wheel(source: Path) -> Path:
    wheels = source / "usb" / "wheels"
    wheels.mkdir(parents=True)
    with zipfile.ZipFile(wheels / WHEEL_NAME, "w") as wheel:
        wheel.writestr("gphoto2/__init__.py", "")
    return source


def u1_run(tmp_path: Path, fit: str = "cp311 aarch64", approve_usb: bool = True) -> PrinterRun:
    root = pretend_u1(tmp_path / "printer", write_layer_on=True, screen_wifi=False)
    runner = RecordingRunner(answers={FIT_COMMAND: CommandOutcome(0, f"{fit}\n")})
    source = with_wheel(unpacked_tarball(tmp_path))
    return PrinterRun(root, source, runner, approve_usb=approve_usb)


def test_on_a_u1_the_companion_is_placed_in_its_own_venv_and_started_at_boot(
    tmp_path: Path,
) -> None:
    run = u1_run(tmp_path)
    run.install()
    companion = run.root / COMPANION_DIR
    assert (companion / "files/bin/layer-intervalometer-usb.py").is_file()
    assert (companion / "venv/lib/python3.11/site-packages/gphoto2/__init__.py").is_file()
    assert VENV_COMMAND in run.runner.commands
    boot_script = (run.root / COMPANION_BOOT).read_text()
    assert (
        "/userdata/layer-intervalometer-usb/venv/bin/python3 -u "
        "/userdata/layer-intervalometer-usb/files/bin/layer-intervalometer-usb.py"
    ) in boot_script
    assert "/run/layer-intervalometer-usb.pid" in boot_script
    hook_lines = [
        line
        for line in (run.root / str(U1_BOOT_HOOK_SCRIPT).lstrip("/")).read_text().splitlines()
        if HOOK_MARK in line
    ]
    assert len(hook_lines) == 2
    assert "/etc/init.d/S95layer-intervalometer-usb start" in run.runner.commands
    assert any("USB camera companion is installed and running" in line for line in run.reports)


def test_installing_again_updates_it_and_adds_no_second_boot_line(tmp_path: Path) -> None:
    run = u1_run(tmp_path)
    run.install()
    run.install()
    script = (run.root / str(U1_BOOT_HOOK_SCRIPT).lstrip("/")).read_text()
    assert script.count(HOOK_MARK) == 2
    assert "/etc/init.d/S95layer-intervalometer-usb stop" in run.runner.commands


@pytest.mark.parametrize(
    ("fit", "reason"),
    [
        ("cp313 aarch64", "is not for this printer's Python"),
        ("cp311 x86_64", "is not for this printer's Python"),
    ],
)
def test_a_python_the_wheel_does_not_fit_leaves_it_out_and_installs_the_rest(
    tmp_path: Path, fit: str, reason: str
) -> None:
    run = u1_run(tmp_path, fit=fit)
    run.install()
    assert not (run.root / COMPANION_DIR).exists()
    assert any(reason in line for line in run.reports)
    assert (run.root / "etc/init.d/S95layer-intervalometer").is_file()


def test_with_no_wheel_in_the_download_it_is_left_out(tmp_path: Path) -> None:
    run = u1_run(tmp_path)
    shutil.rmtree(run.source_root / "usb" / "wheels")
    run.install()
    assert not (run.root / COMPANION_DIR).exists()
    assert any("has no gphoto2 wheel" in line for line in run.reports)


def test_answered_no_it_is_left_out_and_says_how_to_add_it(tmp_path: Path) -> None:
    run = u1_run(tmp_path, approve_usb=False)
    run.install()
    assert not (run.root / COMPANION_DIR).exists()
    assert any("--usb" in line for line in run.reports)


def test_beside_bespok3ds_own_companion_it_is_left_out(tmp_path: Path) -> None:
    run = u1_run(tmp_path)
    (run.root / "userdata/bespok3d/usr/local/plugins/layer-intervalometer-usb").mkdir(parents=True)
    run.install()
    assert not (run.root / COMPANION_DIR).exists()
    assert any("Bespok3d has it installed already" in line for line in run.reports)


def test_on_a_klipper_host_it_is_left_out_for_now(tmp_path: Path) -> None:
    root = tmp_path / "printer"
    runner = pretend_klipper_host(root)
    run = PrinterRun(root, with_wheel(unpacked_tarball(tmp_path)), runner, approve_usb=True)
    run.install()
    assert not (root / "home/maker/layer-intervalometer-usb").exists()
    assert any("Snapmaker U1 only, for now" in line for line in run.reports)


def test_the_uninstall_takes_it_away_with_its_boot_line(tmp_path: Path) -> None:
    run = u1_run(tmp_path)
    run.install()
    run.uninstall()
    assert not (run.root / COMPANION_DIR).exists()
    assert not (run.root / COMPANION_BOOT).exists()
    assert HOOK_MARK not in (run.root / str(U1_BOOT_HOOK_SCRIPT).lstrip("/")).read_text()
    assert "The USB camera companion is removed." in run.reports
