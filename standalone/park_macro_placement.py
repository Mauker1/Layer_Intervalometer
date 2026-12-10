# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The park macro without Bespok3d: its file beside `printer.cfg`, and the line that includes it.

Bespok3d places the macro from the `layer-intervalometer-park` package; here the installer does
the same with the very file that package ships (`park/` in the tarball, DESIGN.md 4.10). The
include goes above the SAVE_CONFIG block, which Klipper rewrites, and is never written twice.

On a U1 the firmware keeps its own copy of `printer.cfg` and copies it over the live one at boot
while the screen's Advanced mode is off (handoff file 04: `S48setup-lava-env`), so the line goes
into that copy too, or the first reboot would take parking away. A file that does not exist is
left alone.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path, PurePosixPath

from install_layout import PRINTER_CFG_NAME, InstallLayout, followed, on_disk

MACRO_FILE_NAME = "layer-intervalometer-park.cfg"
MACRO_SOURCE = PurePosixPath("park") / MACRO_FILE_NAME
INCLUDE_LINE = f"[include {MACRO_FILE_NAME}]"
# Bespok3d's own copy of the park package. Where it is, the macro is Bespok3d's: the installer
# neither places a second one nor, on uninstall, takes Bespok3d's away (his call, 2026-12-10).
BESPOK3D_PARK = PurePosixPath("/userdata/bespok3d/usr/local/plugins/layer-intervalometer-park")
SAVE_CONFIG_MARK = "#*# <---------------------- SAVE_CONFIG"


def with_park_include(config_text: str) -> str:
    """The config with the include above the SAVE_CONFIG block. Unchanged when it is there."""
    if INCLUDE_LINE in config_text.splitlines():
        return config_text
    mark_at = config_text.find(SAVE_CONFIG_MARK)
    head = (config_text if mark_at < 0 else config_text[:mark_at]).rstrip("\n")
    tail = "" if mark_at < 0 else f"\n{config_text[mark_at:]}"
    return f"{head}\n\n{INCLUDE_LINE}\n{tail}"


def without_park_include(config_text: str) -> str:
    """The config without the include, and without the blank line written above it."""
    lines = config_text.splitlines(keepends=True)
    kept: list[str] = []
    for line in lines:
        if line.strip() != INCLUDE_LINE:
            kept.append(line)
            continue
        if kept and not kept[-1].strip():
            kept.pop()
    return "".join(kept)


def printer_configs(root: Path, layout: InstallLayout) -> list[Path]:
    """The live `printer.cfg`, and the firmware's own copy where there is one."""
    config_dirs = [layout.klipper_config_dir]
    if layout.firmware_config_copy_dir is not None:
        config_dirs.append(layout.firmware_config_copy_dir)
    configs = [followed(root, on_disk(root, folder / PRINTER_CFG_NAME)) for folder in config_dirs]
    return [config for config in configs if config.is_file()]


def macro_target(root: Path, layout: InstallLayout) -> Path:
    return on_disk(root, layout.klipper_config_dir / MACRO_FILE_NAME)


def rewrite(config: Path, change_text: Callable[[str], str]) -> bool:
    text_before = config.read_text(encoding="utf-8")
    text_after = change_text(text_before)
    if text_after == text_before:
        return False
    config.write_text(text_after, encoding="utf-8")
    return True


def place_park_macro(root: Path, layout: InstallLayout, source_root: Path) -> bool:
    """The file and the includes in place. True when anything changed, so Klipper must reload."""
    macro_text = (source_root / MACRO_SOURCE).read_text(encoding="utf-8")
    target = macro_target(root, layout)
    file_changed = not target.is_file() or target.read_text(encoding="utf-8") != macro_text
    if file_changed:
        target.write_text(macro_text, encoding="utf-8")
    includes_changed = [
        rewrite(config, with_park_include) for config in printer_configs(root, layout)
    ]
    return file_changed or any(includes_changed)


def remove_park_macro(root: Path, layout: InstallLayout) -> bool:
    """The includes and the file taken away. True when anything changed."""
    includes_changed = [
        rewrite(config, without_park_include) for config in printer_configs(root, layout)
    ]
    target = macro_target(root, layout)
    if not target.exists():
        return any(includes_changed)
    target.unlink()
    return True


def bespok3d_has_park(root: Path) -> bool:
    return on_disk(root, BESPOK3D_PARK).exists()


def park_macro_is_placed(root: Path, layout: InstallLayout) -> bool:
    if macro_target(root, layout).exists():
        return True
    return any(
        INCLUDE_LINE in config.read_text(encoding="utf-8").splitlines()
        for config in printer_configs(root, layout)
    )
