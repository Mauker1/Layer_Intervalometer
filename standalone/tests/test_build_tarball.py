# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The tarball carries the plugin's own files, the installer, the park macro and the USB camera
companion, and nothing else."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

from printer_stand_ins import REPO_ROOT

from build_tarball import CARRIED_PACKAGES, LEFT_OUT_PACKAGES, build_standalone_tarball

VERSION = json.loads((REPO_ROOT / "plugin" / "manifest.json").read_text())["version"]
TOP_FOLDER = f"layer-intervalometer-{VERSION}-standalone"


def test_the_tarball_is_named_for_the_plugin_version_and_holds_one_folder(tmp_path: Path) -> None:
    tarball = build_standalone_tarball(REPO_ROOT, tmp_path)

    assert tarball.name == f"{TOP_FOLDER}.tar.gz"
    with tarfile.open(tarball) as archive:
        names = archive.getnames()
    assert all(name == TOP_FOLDER or name.startswith(f"{TOP_FOLDER}/") for name in names)
    assert f"{TOP_FOLDER}/manifest.json" in names
    assert f"{TOP_FOLDER}/files/bin/layer-intervalometer.py" in names
    assert f"{TOP_FOLDER}/standalone/install.py" in names
    assert f"{TOP_FOLDER}/standalone/templates/u1-boot-script.sh" in names


def test_no_cache_no_test_and_no_build_script_go_to_a_printer(tmp_path: Path) -> None:
    with tarfile.open(build_standalone_tarball(REPO_ROOT, tmp_path)) as archive:
        members = archive.getmembers()

    names = [member.name for member in members]
    assert not [name for name in names if "__pycache__" in name or "/tests" in name]
    assert f"{TOP_FOLDER}/standalone/build_tarball.py" not in names
    assert {(member.uid, member.gid) for member in members} == {(0, 0)}


# Since 0.4.2: the USB camera companion, and every package of the repo held to the tarball (his
# rule of 2026-12-09: the standalone install walks together with Bespok3d).
WHEEL_NAME = "gphoto2-2.6.4-cp311-cp311-manylinux_2_28_aarch64.whl"


def test_the_usb_camera_companion_and_its_wheel_are_carried(tmp_path: Path) -> None:
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    (wheels / WHEEL_NAME).write_bytes(b"a wheel")
    with tarfile.open(build_standalone_tarball(REPO_ROOT, tmp_path / "out", wheels)) as archive:
        names = archive.getnames()
    assert f"{TOP_FOLDER}/usb/manifest.json" in names
    assert f"{TOP_FOLDER}/usb/files/bin/layer-intervalometer-usb.py" in names
    assert f"{TOP_FOLDER}/usb/wheels/{WHEEL_NAME}" in names
    assert not [name for name in names if "/usb/files/wheels" in name]


def test_every_package_of_the_repo_is_carried_or_left_out_on_purpose(tmp_path: Path) -> None:
    packages = {
        json.loads(manifest.read_text())["name"] for manifest in REPO_ROOT.glob("*/manifest.json")
    }
    assert packages == set(CARRIED_PACKAGES) | set(LEFT_OUT_PACKAGES)
    with tarfile.open(build_standalone_tarball(REPO_ROOT, tmp_path)) as archive:
        names = archive.getnames()
    for carried_at in CARRIED_PACKAGES.values():
        assert f"{TOP_FOLDER}/{carried_at}" in names, carried_at
