<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

<p align="center"><img src="images/logo-banner.png" width="800" alt="Layer Intervalometer: timelapse your print with your own camera. A cartoon of a 3D print's layers, a camera, and a smiling box with a USB cable"></p>

# Layer Intervalometer

Your own camera takes the timelapse of a 3D print: once per layer, the printer tells a small box
on a USB cable, and the box presses the camera's shutter. By cable, by infrared, by a servo on the
shutter button, or through a phone over Bluetooth (the phone pairs with the box, not with the
printer). A camera on the printer's USB works too, with no box at all, when it can be fired over
USB, and so does a USB webcam, which the plugin reads itself and whose pictures it keeps on the
printer, or any camera on your network that gives a picture at a snapshot address, a UniFi
Protect camera through its console, or any camera Home Assistant shows.

An intervalometer is the remote that makes a camera take a picture every so often. This one's
interval is a layer.

![Four pictures from one print: the empty bed, the Christmas tree a third of the way up and two thirds up with its prime tower beside it, and the finished tree with its gold star](images/tree-frames.jpg)

**To build one and use it, read the [user guide](GUIDE.md).** The project page, with the story and
the videos, is on [mauker.com.br](https://mauker.com.br/projects/layer-intervalometer/). If it is
useful to you:

[![Support Layer Intervalometer on Ko-fi](video-tool/kofi-button.svg)](https://ko-fi.com/A623L7G)

## From the pictures to the video

The pictures stay on your camera's card; a webcam's are kept on the printer, a folder per print:
the page shows them (View), hands a folder straight to the video tool in a new tab (Make the
video, nothing uploaded), or gives it as a zip. **To turn them into the timelapse, open the
[video tool](https://mauker.com.br/tools/timelapse-video-maker/)**: drop the folder of pictures
on the page, choose the frames a second and the size, and download the MP4. It runs in your own
browser, so nothing is uploaded, and it reads JPEG and the raw files of Canon, Nikon, Sony,
Olympus and OM System. [GUIDE.md section 10](GUIDE.md#101-with-the-video-tool) has the details.

[![The video tool after making a video: the pictures chosen, the settings, and the video ready to play and download](images/video-tool.png)](https://mauker.com.br/tools/timelapse-video-maker/)

## What is in it

| Part | What it is | Version |
| --- | --- | --- |
| The plugin (`plugin/`) | follows the print and decides when a picture is due, and reads a USB webcam itself or asks a camera on the network, a UniFi Protect console or Home Assistant for its picture; its page shows the box, the plan and a record of every print; since 0.10.0 Moonraker's clients can read and steer it too | 0.10.0 |
| The park macro (`park-macro/`) | moves the head out of the camera's way for each picture, and on a U1 for each frame of the printer's own timelapse; after the picture the head goes straight on, or back to the print | 0.4.0 |
| The USB camera companion (`usb-camera/`) | fires a camera plugged into the printer's USB, through gphoto2, with no box | 0.4.2 |
| The box firmware (`firmware/`) | MicroPython on a XIAO ESP32-C3 on the carrier board (or an ESP32-S3 or C5 board, Bluetooth only) | 0.6.1 |
| The video tool (`video-tool/`) | a web page that makes the video from the pictures, JPEG or raw (Canon, Nikon, Sony, Olympus and OM System), on your own computer: [open it](https://mauker.com.br/tools/timelapse-video-maker/) | 1.1.0 |

The plugin is a [Bespok3d](https://github.com/Bespok3d) plugin: Bespok3d runs on stock Klipper
firmware, so nothing here needs a custom firmware flash, and its desktop app installs the signed
`.b3` packages onto the printer. It also installs without Bespok3d, on a Snapmaker U1 or on a
Klipper printer with systemd ([standalone/README.md](standalone/README.md)). The plugin reads how
the print is going and sends the printer no commands, except the values of its own park macro when
parked pictures are on.

## Status

Released: each package has a version of its own and is released when it changes (the table above;
[all releases](https://github.com/Mauker1/Layer_Intervalometer/releases)).

- **Tested on a Snapmaker U1 with Bespok3d:** pictures by layer, by time and for a video of a
  chosen length, parked pictures, the free-running timer, every output of the box, and a camera on
  the printer's USB.
- **Tested without Bespok3d:** the standalone install on a stock Snapmaker U1 and on an Ender 2 Pro
  with Klipper and Mainsail (parked prints included), its start at boot, and its uninstall.
- **Cameras:** Nikon D7000 (cable, infrared, USB), Nikon D3100 (cable, USB), Canon EOS 1000D
  (cable, USB); phones over Bluetooth; a Logitech C920 webcam on a U1 (parked prints with plugin
  0.7.2, through Camera HW Accel and opened by the plugin itself); UniFi G4 Bullet, G3 Instant and
  third-party cameras through UniFi Protect, and a G3 Instant and a Tapo C100 through Home
  Assistant (plugin 0.8.0, parked prints with the G3 and the C100).
  [TESTED_HARDWARE.md](TESTED_HARDWARE.md) has the whole list.
- **The box** runs on our printed carrier board, version 1 (built and tested: every output fired
  from its button; [GUIDE.md](GUIDE.md) section 3.5), or on the same circuit on a 4 x 6 cm perfboard.
- **The video tool** works in Chrome and Safari on a Mac. It needs an `https` page or this
  computer's own, so it is published on a site rather than served from the printer:
  [mauker.com.br/tools/timelapse-video-maker](https://mauker.com.br/tools/timelapse-video-maker/),
  with a copy on this repository's GitHub Pages.

[DESIGN.md](DESIGN.md) is the plan and the full record: what was measured, on which hardware, and
what is still open.

## Layout

```text
plugin/                 the plugin, and the unit b3-builder packs
  manifest.json         the release contract; bumping its version cuts a release
  files/                the payload, mirroring where things land on the printer
    bin/                the entry point the manifest names
    lib/layer_intervalometer/  the service itself
    etc/nginx/locations/ the plugin's own nginx location file
  doc/                  user-facing docs, linked from the catalog entry
  tests/                the suite; needs no printer and no hardware
park-macro/             the park macro, a package of its own
usb-camera/             the USB camera companion, a package of its own
firmware/               the box's own program (MicroPython)
  box/                  the files that go onto the box
  bench/                one-off checks run on a board from the Mac
  tests/                their tests; no board needed
standalone/             the install without Bespok3d: installer, uninstaller, tarball build, tests
video-tool/             the web page that makes the video from the pictures, in the visitor's browser
images/                 the pictures and diagrams in GUIDE.md
hardware/               the carrier board's drawings and build list, what was measured on the test hardware
  kicad/                the printed carrier board: KiCad project and Gerbers
scripts/check.sh        the gate
lib_bespok3d/           submodule: shared gate helpers and workspace detectors
DESIGN.md               the plan, written before the code
GUIDE.md                the user guide: build the box, install, use, make the video
TESTED_HARDWARE.md      every camera, phone, printer, slicer and box tried, and how each fired
```

## Build

```sh
npm install --prefix ~/.b3-builder github:Bespok3d/b3-builder
~/.b3-builder/node_modules/.bin/b3-builder build \
  --source ./plugin --out dist --atom-repo Mauker1/Layer_Intervalometer
```

Install it for testing by dragging the resulting `.b3` onto the Bespok3d desktop app window. Nothing
needs to be published to test it.

## The gate

```sh
bash scripts/check.sh
```

Green before anything is done. It needs the `lib_bespok3d` submodule, so clone with
`--recurse-submodules`.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the setup and the tests. [CLAUDE.md](CLAUDE.md) is the
contract for changes, for humans and for AI assistants alike.

## Sponsorship

<a href="https://www.pcbway.com/"><img src="images/pcbway-logo.svg" width="240" alt="PCBWay"></a>

[PCBWay](https://www.pcbway.com/) sponsors the manufacturing of the printed carrier board's
boards, and makes them. The sponsorship covers the boards only. Thank you, PCBWay!

## Licence

GNU Affero General Public License v3.0 or later. See [LICENSE](LICENSE).
