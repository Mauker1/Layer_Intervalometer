#!/usr/bin/env bash
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# This repo's gate. Exits non-zero on any failure. Run it from anywhere; it works from its own root
# and reaches into no sibling checkout.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# lib_bespok3d is a submodule of this repo rather than a sibling checkout, so the path is local.
# This is the one line that knows where the shared tooling lives; see lib_bespok3d/tooling/README.md.
B3D_TOOLING="${B3D_TOOLING:-$REPO_ROOT/lib_bespok3d/tooling}"
if [ ! -f "$B3D_TOOLING/gate-lib.sh" ]; then
    echo "ERROR: $B3D_TOOLING/gate-lib.sh is missing. The lib_bespok3d submodule is not checked out." >&2
    echo "       git submodule sync --recursive && git submodule update --init --recursive" >&2
    exit 2
fi
# shellcheck source=/dev/null
. "$B3D_TOOLING/gate-lib.sh"

cd "$REPO_ROOT" || exit 1

PLUGIN_DIR="$REPO_ROOT/plugin"
FIRMWARE_DIR="$REPO_ROOT/firmware"
STANDALONE_DIR="$REPO_ROOT/standalone"
USB_CAMERA_DIR="$REPO_ROOT/usb-camera"
VIDEO_TOOL_DIR="$REPO_ROOT/video-tool"
# The package lives under files/lib because that is where it lands on the printer, so mypy needs to
# be told where to resolve `layer_intervalometer` from. The box's files sit flat in firmware/box and
# import each other by bare name, as they do on the box, so that folder is on the path too.
export MYPYPATH="$PLUGIN_DIR/files/lib:$FIRMWARE_DIR/box"

echo ""
echo "layer-intervalometer gate"

b3d_python_tools

# Scoped to the plugin, never to the repo root: at the root these would walk the submodule's own
# tree, which gates itself and is not ours to rewrite.
run_check "ruff"   ruff_in_dir "$PLUGIN_DIR" files tests
run_check "mypy"   mypy_in_dir "$PLUGIN_DIR" files/lib/layer_intervalometer tests
# On its own: Moonraker names a component after its file, so this one has our package's name.
MYPYPATH="" run_check "component mypy" mypy_in_dir "$PLUGIN_DIR" files/moonraker
run_check "pytest" pytest_in_dir "$PLUGIN_DIR" tests

# The box firmware's plain logic. It runs on MicroPython on the box, and it is linted, typed and
# tested here on the same 3.11 as the plugin; firmware/tests holds it to what MicroPython has.
# firmware/bench is linted only: its scripts import the board's own modules (bluetooth, machine),
# which do not exist on this interpreter, so mypy and pytest have nothing to load them with.
run_check "firmware ruff"   ruff_in_dir "$FIRMWARE_DIR" box bench tests
run_check "firmware mypy"   mypy_in_dir "$FIRMWARE_DIR" box tests
run_check "firmware pytest" pytest_in_dir "$FIRMWARE_DIR" tests

# The USB camera companion (DESIGN.md section 4.8), a package of its own with its own venv on the
# printer. Its package lives under files/lib as the plugin's does, so mypy is told where for this
# run only. gphoto2 is not installed here: the companion imports it at run time, and the tests use
# a pretend one.
run_check "usb-camera ruff"   ruff_in_dir "$USB_CAMERA_DIR" files tests
MYPYPATH="$USB_CAMERA_DIR/files/lib" run_check "usb-camera mypy" \
    mypy_in_dir "$USB_CAMERA_DIR" files/lib/layer_intervalometer_usb tests
run_check "usb-camera pytest" pytest_in_dir "$USB_CAMERA_DIR" tests

# The standalone install (DESIGN.md section 4.9): Python run on the printer by a person, outside
# the .b3. Its files sit flat and import each other by bare name, as they do in the unpacked
# tarball, so mypy is told where they are for this run only.
run_check "standalone ruff"   ruff_in_dir "$STANDALONE_DIR" .
MYPYPATH="$STANDALONE_DIR" run_check "standalone mypy" mypy_in_dir "$STANDALONE_DIR" .
run_check "standalone pytest" pytest_in_dir "$STANDALONE_DIR" tests

# The video tool (video-tool/README.md): a web page in plain JavaScript modules, no build and no
# npm packages, tested with node's own runner, as the shared detectors are.
run_check "video-tool tests" node --test "$VIDEO_TOOL_DIR"/tests/*.test.mjs

release_trigger_check "$REPO_ROOT"
manifest_origin_check "$REPO_ROOT"
workflow_pinning_check "$REPO_ROOT"

# --suffix .conf so the nginx location file is covered, and .html the video tool's page; the guard's
# defaults stop at the formats most repos author. notes/ and _trash/ are deliberately absent: neither is committed or shipped.
em_dash_check \
    "$PLUGIN_DIR" \
    "$USB_CAMERA_DIR" \
    "$FIRMWARE_DIR" \
    "$STANDALONE_DIR" \
    "$VIDEO_TOOL_DIR" \
    "$REPO_ROOT/scripts" \
    "$REPO_ROOT/hardware" \
    "$REPO_ROOT/README.md" \
    "$REPO_ROOT/GUIDE.md" \
    "$REPO_ROOT/DESIGN.md" \
    "$REPO_ROOT/CHANGELOG_DEV.md" \
    "$REPO_ROOT/CLAUDE.md" \
    "$REPO_ROOT/CONTRIBUTING.md" \
    "$REPO_ROOT/AGENTS.md" \
    "$REPO_ROOT/SECURITY.md" \
    "$REPO_ROOT/.github" \
    --suffix .conf \
    --suffix .html \
    --suffix .yml \
    --suffix .service

shellcheck_repo "$REPO_ROOT/scripts" "$PLUGIN_DIR" "$USB_CAMERA_DIR" "$STANDALONE_DIR"

gate_summary || exit 1
