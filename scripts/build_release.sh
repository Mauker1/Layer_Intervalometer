#!/usr/bin/env bash
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Build everything one release tag publishes, into one folder, and the release notes beside it.
# The release workflow runs this; so can anyone, on their own machine, to see what a tag would
# publish before pushing it.
#
#   bash scripts/build_release.sh plugin-<name>-v<version> [out-dir]
#
# What a tag publishes (his calls: one tag per package, 2026-12-05; listed in the Bespok3d store
# too, 2026-12-06):
#
#   plugin-layer-intervalometer-v<x>       the plugin's .b3, the standalone tarball (the install
#                                          without Bespok3d), and a zip of the box firmware as
#                                          bytecode, named by the box's own firmware version
#   plugin-layer-intervalometer-park-v<x>  the park macro's .b3
#   plugin-layer-intervalometer-usb-v<x>   the USB camera companion's .b3, its gphoto2 wheel baked
#
# Every tag also leaves the package's store entry (<name>.live.atom.json, written by the builder)
# and its README and CHANGELOG named <name>-<version>-README.md and -CHANGELOG.md: the store page
# reads the docs released with the version it offers, and b3-builder's finalize-atom-urls finds
# them under exactly those names.
#
# Needs: jq, zip, python3, the b3-builder CLI (B3_BUILDER, default ~/.b3-builder's), and for the
# plugin's tag mpy-cross 1.29 (`pipx install "mpy-cross==1.29.*"`). A package is signed when
# B3D_SIGNING_KEY holds an armored private key (the builder reads it from there, never from argv),
# and left unsigned otherwise. Nothing here publishes: the workflow uploads what this leaves.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RELEASE_TAG="${1:?usage: scripts/build_release.sh plugin-<name>-v<version> [out-dir]}"
OUT_DIR="${2:-$REPO_ROOT/dist/release}"
B3_BUILDER="${B3_BUILDER:-$HOME/.b3-builder/node_modules/.bin/b3-builder}"
ATOM_REPO="Mauker1/Layer_Intervalometer"
PLUGIN_NAME="layer-intervalometer"

cd "$REPO_ROOT"

# The tag names a package this repo holds, at the version its manifest declares, or nothing is built.
sh scripts/tag_version_guard.sh "$RELEASE_TAG"

package_name="${RELEASE_TAG#plugin-}"
package_name="${package_name%-v*}"

# The folder whose manifest names the package: plugin/, park-macro/ or usb-camera/.
package_dir() {
    local manifest
    for manifest in */manifest.json; do
        if [ "$(jq -r '.name' "$manifest")" = "$1" ]; then
            dirname "$manifest"
            return
        fi
    done
    echo "no folder of this repo holds $1" >&2
    return 1
}

# The changelog section of one version, without its heading: the release's notes.
changelog_section() {
    local changelog="$1" version="$2"
    awk -v heading="## $version" '
        $0 == heading { inside = 1; next }
        inside && /^## / { exit }
        inside { print }
    ' "$changelog"
}

# The package's README and CHANGELOG as release files, under the names b3-builder's
# release-doc-urls.ts looks for (docAssetName: <plugin>-<version>-<file>).
copy_release_docs() {
    local source_dir="$1" version="$2"
    cp "$source_dir/doc/README.md" "$OUT_DIR/$package_name-$version-README.md"
    cp "$source_dir/doc/CHANGELOG.md" "$OUT_DIR/$package_name-$version-CHANGELOG.md"
}

# A package with a requirements.txt has dependencies to bake for the printer (the USB companion).
build_package() {
    local source_dir="$1"
    local bake_flag=()
    if [ -f "$source_dir/requirements.txt" ]; then
        bake_flag=(--bake)
    fi
    "$B3_BUILDER" build --source "./$source_dir" --out "$OUT_DIR" --atom-repo "$ATOM_REPO" \
        "${bake_flag[@]}"
}

# The box's files as the board runs them: every module as bytecode, and main.py as source. Only the
# modules box/ holds today go in, so a stale .mpy left in the build folder by an older firmware
# never reaches a release.
build_box_zip() {
    local firmware_version box_zip staging source_file module_name
    firmware_version="$(sed -n 's/^FIRMWARE_VERSION = "\(.*\)"$/\1/p' firmware/box/box_main.py)"
    box_zip="$OUT_DIR/layer-intervalometer-box-firmware-$firmware_version.zip"
    bash firmware/build-box.sh
    staging="$(mktemp -d)"
    for source_file in firmware/box/*.py; do
        module_name="$(basename "$source_file" .py)"
        if [ "$module_name" = "main" ]; then
            cp "$source_file" "$staging/main.py"
            continue
        fi
        cp "firmware/build/box/$module_name.mpy" "$staging/"
    done
    (cd "$staging" && zip -q -X "$box_zip" ./*)
    echo "Box firmware $firmware_version: $box_zip"
}

# The USB camera companion's gphoto2 wheel, for the U1 (aarch64, CPython 3.11), as the builder
# bakes it for the companion's own .b3: pinned in its requirements.txt (0.4.1).
download_companion_wheel() {
    local wheels="$1"
    python3 -m pip download --quiet --only-binary=:all: --no-deps \
        --platform manylinux_2_28_aarch64 --python-version 3.11 --implementation cp --abi cp311 \
        -r usb-camera/requirements.txt -d "$wheels"
}

build_standalone_tarball() {
    local tarball wheels
    wheels="$(mktemp -d)"
    download_companion_wheel "$wheels"
    tarball="$(python3 standalone/build_tarball.py --wheels "$wheels" | tail -n 1)"
    cp "$tarball" "$OUT_DIR/"
    echo "Standalone install: $OUT_DIR/$(basename "$tarball")"
}

# The workflow uploads every file in the folder, so it starts empty: nothing from an earlier run, or
# from another tag, can ride along. This script never deletes; empty it, or name another folder.
mkdir -p "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
if [ -n "$(ls -A "$OUT_DIR")" ]; then
    echo "$OUT_DIR is not empty: empty it, or pass another folder" >&2
    exit 1
fi
source_dir="$(package_dir "$package_name")"
version="$(jq -r '.version' "$source_dir/manifest.json")"

build_package "$source_dir"
copy_release_docs "$source_dir" "$version"
if [ "$package_name" = "$PLUGIN_NAME" ]; then
    build_standalone_tarball
    build_box_zip
fi

changelog_section "$source_dir/doc/CHANGELOG.md" "$version" > "$OUT_DIR/release-notes.md"
if [ ! -s "$OUT_DIR/release-notes.md" ]; then
    echo "$source_dir/doc/CHANGELOG.md has no section for $version: write it before tagging" >&2
    exit 1
fi
if [ "$package_name" = "$PLUGIN_NAME" ]; then
    cat >> "$OUT_DIR/release-notes.md" <<NOTES

## Which file is which

- \`layer-intervalometer-$version.b3\`: the plugin as Bespok3d installs it. In the Bespok3d app,
  install it from the store, which fetches this same file.
- \`layer-intervalometer-$version-standalone.tar.gz\`: the same plugin without Bespok3d, on a
  Snapmaker U1 or a Klipper printer with systemd
  ([how](https://github.com/$ATOM_REPO/blob/main/standalone/README.md)).
- \`layer-intervalometer-box-firmware-*.zip\`: the box's program, to copy onto the board
  ([how](https://github.com/$ATOM_REPO/blob/main/GUIDE.md#4-put-the-firmware-on-the-box)).

The park macro and the USB camera companion have releases of their own; the standalone install
carries both, and asks before adding each. The whole way from parts
to a finished video is the [user guide](https://github.com/$ATOM_REPO/blob/main/GUIDE.md).
NOTES
fi

echo "Built for $RELEASE_TAG into $OUT_DIR:"
ls -l "$OUT_DIR"
