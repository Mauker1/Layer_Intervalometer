#!/usr/bin/env python3
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Packs the standalone install into one tarball, on a development machine.

The plugin's manifest and files, the same ones the `.b3` carries, with this installer beside them,
and the park macro of the companion package (`park/`, DESIGN.md 4.10),
so the service's code exists once in the repo (DESIGN.md section 4.9). Run from anywhere:
`python3 standalone/build_tarball.py`, which writes into `dist/`.

Since 0.4.2 the USB camera companion too (`usb/`, `companion_placement.py`): its manifest and
`files/`, and its gphoto2 wheel from `--wheels`, a folder the release build downloads it into (the
wheel is not in the repo; the builder bakes it for the `.b3` the same way). Every package of the
repo is carried, or named in `LEFT_OUT_PACKAGES` with the reason, and a test holds the two lists to
the repo's manifests, so a new package cannot be missed again (his rule of 2026-12-09: the
standalone install walks together with Bespok3d).
"""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parent.parent
# The same file the `layer-intervalometer-park` package places through Bespok3d.
PARK_MACRO = Path("park-macro/files/klipper/layer-intervalometer-park.cfg")
COMPANION = Path("usb-camera")
# Each package of the repo and where the tarball carries it.
CARRIED_PACKAGES = {
    "layer-intervalometer": "manifest.json",
    "layer-intervalometer-park": f"park/{PARK_MACRO.name}",
    "layer-intervalometer-usb": "usb/manifest.json",
}
# Packages of the repo the tarball leaves out, each with why. None today.
LEFT_OUT_PACKAGES: dict[str, str] = {}
LEFT_OUT = {
    "__pycache__",
    "tests",
    ".DS_Store",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "build_tarball.py",
}


def build_standalone_tarball(repo_root: Path, out_dir: Path, wheels: Path | None = None) -> Path:
    plugin_dir = repo_root / "plugin"
    manifest = json.loads((plugin_dir / "manifest.json").read_text(encoding="utf-8"))
    top_folder = f"layer-intervalometer-{manifest['version']}-standalone"
    out_dir.mkdir(parents=True, exist_ok=True)
    tarball = out_dir / f"{top_folder}.tar.gz"
    with tarfile.open(tarball, "w:gz") as archive:
        archive.add(plugin_dir / "manifest.json", f"{top_folder}/manifest.json", filter=packed)
        archive.add(plugin_dir / "files", f"{top_folder}/files", filter=packed)
        archive.add(repo_root / "standalone", f"{top_folder}/standalone", filter=packed)
        archive.add(repo_root / PARK_MACRO, f"{top_folder}/park/{PARK_MACRO.name}", filter=packed)
        companion = repo_root / COMPANION
        archive.add(companion / "manifest.json", f"{top_folder}/usb/manifest.json", filter=packed)
        archive.add(companion / "files", f"{top_folder}/usb/files", filter=packed_without_wheels)
        for wheel in sorted(wheels.glob("*.whl")) if wheels is not None else []:
            archive.add(wheel, f"{top_folder}/usb/wheels/{wheel.name}", filter=packed)
    return tarball


def packed_without_wheels(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    """The companion's files, less a `files/wheels` a local build of its `.b3` baked there: the
    tarball's one wheel is the release build's, in `usb/wheels`."""
    if "/usb/files/wheels" in member.name:
        return None
    return packed(member)


def packed(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    """Leaves out caches and tests, and gives every member to root, as it lands on a printer."""
    if any(part in LEFT_OUT for part in PurePosixPath(member.name).parts):
        return None
    member.uid = 0
    member.gid = 0
    member.uname = "root"
    member.gname = "root"
    return member


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pack the standalone install.")
    parser.add_argument("--wheels", type=Path, help="The USB camera companion's wheels.")
    options = parser.parse_args()
    built = build_standalone_tarball(REPO_ROOT, REPO_ROOT / "dist", options.wheels)
    print(built.relative_to(REPO_ROOT))
    sys.exit(0)
