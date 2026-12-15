<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Contributing

This repo publishes the `layer-intervalometer` plugin for Bespok3d, a printer-agnostic plugin
manager for Klipper printers that runs on stock firmware. The plugin presses your own camera's
shutter once per layer. As of 0.0.1 it only installs; [DESIGN.md](DESIGN.md) is the plan for the
rest.

## Before you write code

Read [CLAUDE.md](CLAUDE.md). It is the contract for changes here: the plugin model (a plugin declares
WHAT the printer should end up with, never a script that runs on the printer), the non-negotiables
(RULE ZERO: no em-dash or en-dash; every identifier carries domain meaning; nesting beyond one level
is suspicious; rule of three; never commit a real secret, LAN value or device serial number), what
the plugin refuses to do, and the working procedure. If you use an AI assistant, point it at that
file; `AGENTS.md` sends non-Claude tools there too.

The full plugin documentation lives with the build tool:
[Bespok3d/b3-builder/doc](https://github.com/Bespok3d/b3-builder/tree/main/doc).

## Setup

| Tool | Why |
| --- | --- |
| git | cloning with the submodule |
| Python 3.11 | the printer's runtime; the gate pins it and refuses to run on another version. With `uv` installed, the gate provisions 3.11 itself |
| Node 20 or newer | runs the shared detectors (the em-dash guard, workflow pinning) |
| shellcheck | lints this repo's shell scripts |

Clone with the submodule. `lib_bespok3d` (public) carries the shared gate helpers, and nothing in
this repo checks out green without it:

```sh
git clone --recurse-submodules https://github.com/Mauker1/Layer_Intervalometer.git
```

Already cloned without it? Run this once from the repo root:

```sh
git submodule sync --recursive && git submodule update --init --recursive
```

The gate builds its own Python tool venv under `lib_bespok3d/tooling/` the first time you run it.
Nothing is installed into your system Python.

**This plugin has no runtime dependencies.** It is written against the Python standard library only,
so there is nothing to `pip install` before the tests will run, no `requirements.txt`, no baked
wheels. Keep it that way: a dependency here has to earn a venv on the printer.

## The gate

```sh
bash scripts/check.sh
```

It runs ruff, mypy and pytest over the plugin's Python, the same three over the box firmware's
plain logic in `firmware/` and over the standalone install in `standalone/`, node's own test runner
over the video tool in `video-tool/`, then the shared
workspace detectors
(release-trigger, manifest-origin, workflow pinning, the em-dash guard, shellcheck). On a failure,
fix the cause. If a detector is genuinely wrong about one line, justify that one line at the smell
(`# gate-allow <metric>: <reason>`); never mute a check to make a number go down.

**Check that shellcheck actually ran.** Where it is not installed, the gate prints
`skipped (not installed)` and the summary still says all checks passed. If you touched any shell,
confirm the line in the output.

CI runs the plugin's tests and the box firmware's on every pull request and branch push
(`.github/workflows/tests.yml`: `plugin/tests/run.sh`, then pytest over `firmware/tests`). It
does not run the rest of the gate: it does not check out the `lib_bespok3d` submodule, which was
private when CI was set up and is public now. A green `tests` check is therefore not a green gate.

## Tests

Tests live in `plugin/tests/` and need no printer and no hardware. The box firmware has its own
in `firmware/tests/`, which need no board; [firmware/README.md](firmware/README.md) says what a
file that runs on MicroPython may and may not use.

- **Manifest tests**, for the promises that only fail after an install: every placed file exists,
  every service argument naming a plugin file points at a real one, the declared port is the one the
  service is told to bind, and every exact path nginx publishes is one the service serves.
- **Server tests**, which start the real service on a port the operating system picks and talk to
  it over HTTP. They use an opener that ignores proxy settings, so a machine with `HTTP_PROXY` set
  tests the service and not its proxy.
- **Page tests**, which are cheap assertions on the rendered HTML and stand in for a browser the
  gate does not have. The page must emit no absolute path of its own.

A fix ships with a regression test in the same change: one that fails on the old behaviour and
passes on the new.

Two things are easy to get wrong:

- **Every URL the page emits must be relative.** nginx publishes the plugin under a prefix, strips
  it before proxying, and never tells the service what it was.
- **Run with `PYTHONDONTWRITEBYTECODE=1`.** The entry point puts `plugin/files/lib` on the path,
  so without it Python leaves `__pycache__` under `plugin/files/`, the builder packs it, and the
  daemon refuses the package. A test checks for exactly that.

## Running the service on your own machine

It is standard library Python, so it does not need the daemon, nginx or a `.b3` to run:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 plugin/files/bin/layer-intervalometer.py --port 8096
```

Then open `http://127.0.0.1:8096/`.

A Mac has no `/dev/serial/by-id`, so to try it against a box plugged into the Mac, name the box's
port; the service tries it before anything else (and refuses a name that says Klipper or a
device named by number):

```sh
PYTHONDONTWRITEBYTECODE=1 python3 plugin/files/bin/layer-intervalometer.py --port 8096 \
  --box-port /dev/cu.usbmodem101
```

Here nothing guards `/status`, `/settings` or `/test-shot`: nginx does that on the printer, and the service
only ever listens on loopback. The page's **Fire a test shot** button works the same here as on
the printer; to ask for a shot without the page:

```sh
curl -s -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8096/test-shot
```

The service also follows the print through Moonraker, at `http://127.0.0.1:7125` unless told
otherwise. On a Mac nothing answers there, and the page says Moonraker does not answer; that is
expected. To follow a real printer from the Mac, point `--moonraker` at the printer's Moonraker
(whether it answers a machine on the network depends on its `trusted_clients`; a refusal shows on
the page as refused). Once Take pictures is switched on in the page's settings, every print it
sees is shot by the box on the Mac. Without `--settings-file` and `--shot-record-file` the
settings and the record live in memory and a restart forgets them; give both to keep them:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 plugin/files/bin/layer-intervalometer.py --port 8096 \
  --box-port /dev/cu.usbmodem101 --moonraker http://printer.example:7125 \
  --settings-file /tmp/layer-intervalometer/settings.json \
  --shot-record-file /tmp/layer-intervalometer/shots.json
```

To start and stop the free-running timer without the page, post `{}` to `/timer/start` and
`/timer/stop` the same way. To switch pictures on without the page:

```sh
curl -s -X POST -H 'Content-Type: application/json' -d '{"take_pictures": true}' http://127.0.0.1:8096/settings
```

## Building locally

The builder is installed into its own prefix. Do not use `npx b3-builder`: it resolves to whatever
copy npm cached earlier, which silently builds against an out of date manifest schema. And do not
run a plain `npm install` here: with no `package.json` in this repo it installs into the nearest one
above it.

```sh
npm install --prefix ~/.b3-builder github:Bespok3d/b3-builder
~/.b3-builder/node_modules/.bin/b3-builder build \
  --source ./plugin --out dist --atom-repo Mauker1/Layer_Intervalometer
```

No `--bake` is needed while the plugin has no Python dependencies. The USB camera companion has
one (gphoto2, `usb-camera/requirements.txt`) and is built with it:

```sh
~/.b3-builder/node_modules/.bin/b3-builder build \
  --source ./usb-camera --out dist --atom-repo Mauker1/Layer_Intervalometer --bake
```

It needs b3-builder with `manylinux_2_28` for a plugin's own venv (its PR #2, on `dev` since
2026-12-03; install with `github:Bespok3d/b3-builder#dev` until it reaches `main`). Built that way
on 2026-12-05, the package carried `gphoto2-2.6.4-cp311-cp311-manylinux_2_28_aarch64.whl`, the
wheel that runs on a U1 (DESIGN.md section 4.8). Check what you produced before installing it:

```sh
unzip -l dist/layer-intervalometer-<version>.b3
```

Nothing may be in the archive that is not in the packed manifest's `files[]`: the daemon refuses a
package with an unlisted member, so a stray `.DS_Store` is a failed install, not a cosmetic problem.

Install it for testing by dragging the `.b3` onto the Bespok3d desktop app window. Bump the patch
version on every build you test, so you are never wondering which one is installed.

## The standalone install

`standalone/` installs the plugin without Bespok3d ([standalone/README.md](standalone/README.md),
DESIGN.md section 4.9). It is not part of the `.b3`. Build its tarball into `dist/` with:

```sh
python3 standalone/build_tarball.py
```

## The video tool

`video-tool/` is the web page that makes the timelapse video in the visitor's browser
([video-tool/README.md](video-tool/README.md)). It is plain JavaScript modules: no build step, no
npm packages, and nothing of it goes into a `.b3`. Its tests run with node's own runner, in the
gate and in `tests.yml`:

```sh
node --test video-tool/tests/*.test.mjs
```

To try the page, serve the folder from the repository's root (browsers refuse modules from
`file://`) and open <http://localhost:8000>:

```sh
python3 -m http.server 8000 -d video-tool
```

`.github/workflows/pages.yml` publishes it to the repository's GitHub Pages site when it changes on
`main`. Pages on a private repository needs a paid plan, so it first runs once the repository is
public, with Settings, Pages, Source set to "GitHub Actions".

## Releasing

A release is a version tag, pushed by the maintainer, one tag per package (his calls,
2026-12-05). It publishes a GitHub release and submits the package's entry to the Bespok3d store
(his call, 2026-12-06), as a pull request to `Bespok3d/main-index` that the index maintainers merge.

| Tag | Publishes |
| --- | --- |
| `plugin-layer-intervalometer-v<x>` | the plugin's `.b3`, the standalone tarball, and the box firmware as a zip of bytecode, named by `FIRMWARE_VERSION` in `firmware/box/box_main.py`; marked the latest release |
| `plugin-layer-intervalometer-park-v<x>` | the park macro's `.b3` |
| `plugin-layer-intervalometer-usb-v<x>` | the USB camera companion's `.b3`, gphoto2 baked in |

`<x>` is the version in that package's `manifest.json`, and its `doc/CHANGELOG.md` has a section
for it: the section is the release's notes. `scripts/tag_version_guard.sh` refuses any other tag.

Every release also carries the package's `README.md` and `CHANGELOG.md` as
`<name>-<version>-README.md` and `-CHANGELOG.md`: the store page shows the docs released with the
version it offers.

Before the tag, the release's pull request carries its docs, as its checklist says
(`.github/pull_request_template.md`): the store's description in `plugin/manifest.json`, the
README, the GUIDE, the page's guides and DESIGN.md where the change touches them.
`plugin/tests/test_release_docs.py` fails the gate when a way of firing goes unnamed in the
description, README or GUIDE, or the README's version table is behind.

`.github/workflows/release.yml` runs the tests (`tests.yml`), then `scripts/build_release.sh` with
the publisher key, then creates the release, then points the store entry at the release's files
and submits it. It refuses to run without the repo secrets `REGISTRY_SIGNING_KEY` (the armored
private half of the key Print Scheduler signs with, published at `Mauker1/bespok3d-publisher`) and
`CONTRIBUTOR_TOKEN` (the token Print Scheduler submits with: it can fork `Bespok3d/main-index` and
open a pull request, nothing more), and never overwrites a release that exists. The b3-builder it uses is
pinned to a commit on `dev` (PR #2, for the USB companion's wheel); move the pin to `main` once
`dev` is merged there.

To see what a tag would publish before pushing it, run the same script on your machine (unsigned
unless `B3D_SIGNING_KEY` holds a key; it needs jq, zip, the builder from `dev` and `mpy-cross` 1.29):

```sh
bash scripts/build_release.sh plugin-layer-intervalometer-v<x> dist/release-check
```

Then, for real. First bring the fork the store pull request is opened from up to date:

```sh
gh repo sync Mauker1/main-index --source Bespok3d/main-index --branch main
```

```sh
git tag plugin-layer-intervalometer-v<x>
git push origin plugin-layer-intervalometer-v<x>
```

When the run is green, merge (or ask for) the pull request it opened on `Bespok3d/main-index`; the
store lists the new version once the index is assembled and signed on `main`.

## Constraints

- The maintainer owns git history and releases.
- Never SSH-mutate or reconfigure a live printer without explicit authorization; a serial port on a
  printer may be a live Klipper MCU link. Read-only diagnosis is fine.
- This plugin will open a serial device on a machine whose other serial devices drive the printer.
  Anything that widens which device it will open is a change to a safety surface and needs its
  reasoning written down, not just the code.
