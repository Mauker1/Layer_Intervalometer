# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A release brings its docs: what a test can hold of them (his rule, 2026-12-15).

The webcam shipped in 0.7.0 and the store's description still did not name it at 0.7.3. What a
person reads before installing (the store's description, the repo's README) and while setting up
(the GUIDE) has to keep up with what the plugin does. Two things are mechanical and held here:

- **Every way the plugin fires is named** in the store description, the README and the GUIDE,
  read from the plugin's own list of outputs, so a new output fails the gate until all three name
  it. Its word is the one people use for it (a phone, not "bluetooth").
- **The README's version table** says the version each part really has.

The rest takes judgment (is the GUIDE's section for a new feature written, does the README's
feature list say it) and is the release pull request's checklist
(`.github/pull_request_template.md`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from layer_intervalometer.setting_checks import OPT_IN_OUTPUT_KINDS, OUTPUT_KINDS

REPO = Path(__file__).parents[2]
PLUGIN_MANIFEST = REPO / "plugin" / "manifest.json"

# The word a reader looks for, for each output kind the settings know.
OUTPUT_WORDS = {
    "bluetooth": "phone",
    "cable": "cable",
    "infrared": "infrared",
    "usb": "USB",
    "servo": "servo",
    "webcam": "webcam",
}

def read_text(relative_path: str) -> str:
    return (REPO / relative_path).read_text(encoding="utf-8")


def manifest_version(package_folder: str) -> str:
    return str(json.loads(read_text(f"{package_folder}/manifest.json"))["version"])


def firmware_version() -> str:
    found = re.search(r'^FIRMWARE_VERSION = "([^"]+)"', read_text("firmware/box/box_main.py"), re.M)
    assert found, "FIRMWARE_VERSION is no longer where this test reads it"
    return found.group(1)


def store_description() -> str:
    return str(json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8"))["description"])


# The README's version table: each part's row, and where its real version is read.
VERSION_SOURCES = {
    "The plugin (`plugin/`)": lambda: manifest_version("plugin"),
    "The park macro (`park-macro/`)": lambda: manifest_version("park-macro"),
    "The USB camera companion (`usb-camera/`)": lambda: manifest_version("usb-camera"),
    "The box firmware (`firmware/`)": firmware_version,
    "The video tool (`video-tool/`)": lambda: read_text("video-tool/VERSION").strip(),
}


def readme_versions() -> dict[str, str]:
    rows = re.findall(r"^\| (.+?) \| .+ \| ([0-9][^ |]*) \|$", read_text("README.md"), re.M)
    return dict(rows)


def test_every_output_the_settings_know_has_a_word_here() -> None:
    assert set(OUTPUT_WORDS) == set(OUTPUT_KINDS + OPT_IN_OUTPUT_KINDS)


@pytest.mark.parametrize("output_kind", OUTPUT_KINDS + OPT_IN_OUTPUT_KINDS)
@pytest.mark.parametrize(
    "where",
    ["the store's description", "README.md", "GUIDE.md"],
)
def test_every_way_the_plugin_fires_is_named_where_people_read(
    output_kind: str, where: str
) -> None:
    text = store_description() if where == "the store's description" else read_text(where)
    word = OUTPUT_WORDS[output_kind]
    assert word.lower() in text.lower(), (
        f"{where} does not name the {output_kind} output ({word!r}): a release brings its docs"
    )


def test_the_readmes_version_table_says_each_parts_real_version() -> None:
    table = readme_versions()
    assert set(table) == set(VERSION_SOURCES), "the README's version table lost or gained a row"
    for part, real_version in VERSION_SOURCES.items():
        assert table[part] == real_version(), f"the README says {part} is {table[part]}"
