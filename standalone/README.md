<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Installing Layer Intervalometer without Bespok3d

The same service, page and web addresses as the Bespok3d plugin, installed by a small Python
program you run on the printer. It is one or the other: if Bespok3d has the plugin installed,
uninstall it there first, and the installer refuses until you do.

**State: written and tested against pretend printers; installed on a Klipper printer with
systemd (an Ender 2 Pro on a Raspberry Pi 4) on 2026-11-27; on a stock U1 on 2026-11-30, where
the service did not start after a reboot until 0.0.18.** The plan and
what was measured behind it are in [DESIGN.md](../DESIGN.md), section 4.9.

It works on two kinds of printer:

- **A Snapmaker U1** on stock firmware. The code goes in `/userdata/layer-intervalometer`, which a
  firmware update keeps.
- **A Klipper printer on a Raspberry Pi or similar**, where Klipper runs as a systemd service under
  its own user (a KIAUH install, for example). The code goes in that user's home, the settings in
  `~/printer_data/layer-intervalometer`, the log in `~/printer_data/logs`.

## What you need

The tarball, `layer-intervalometer-<version>-standalone.tar.gz`, and SSH access to the printer as
root (on a Pi, your own user with `sudo`). In the commands below, replace `<version>` and
`<printer>` with yours.

## On a Snapmaker U1

1. From your computer, copy the tarball to the printer:

   ```sh
   scp layer-intervalometer-<version>-standalone.tar.gz root@<printer>:/tmp/
   ```

2. Log in, unpack it and run the installer:

   ```sh
   ssh root@<printer>
   cd /tmp && python3 -m tarfile -e layer-intervalometer-<version>-standalone.tar.gz .
   python3 layer-intervalometer-<version>-standalone/standalone/install.py
   ```

3. **The write layer.** A U1 throws away changes to its system files at every boot unless its write
   layer is on (the file `/oem/.debug`). The service needs it to start at boot, and the web page
   needs one line added to the printer's nginx. If it is off, the installer explains this and asks
   before turning it on. Before it does, it puts the Wi-Fi saved on the screen in use and keeps it in
   `/userdata/cfg/wpa_config.conf`, so the printer does not lose its network. Answer anything but yes
   and nothing is changed. Bespok3d does the same when it enrolls a printer.

4. **The park macro.** The installer then asks whether to add the park macro, which moves the
   print head out of the camera's way for each picture when the plugin's page asks for it. Yes
   (the default) places `layer-intervalometer-park.cfg` beside `printer.cfg`, includes it there
   (and in the firmware's own copy of `printer.cfg`, which a U1 restores at boot while Advanced
   mode is off), and restarts Klipper once to load it. It refuses, before changing anything,
   while a print is running. `--park` or `--no-park` answer the question unasked. Parking also
   needs one line in your slicer's Timelapse G-code, `LI_PARK_SHOT LAYER={layer_num}`; the
   plugin's page says so. Where Bespok3d has the park macro installed (since 0.4.2), the question
   is not asked: that copy is used, and the uninstaller leaves it in place too.

5. **The USB camera companion** (since 0.4.2, on a U1). The installer then asks whether to add
   the companion, which fires a camera plugged into the printer's USB, with no box or beside one.
   Yes (the default) places it in `/userdata/layer-intervalometer-usb/`, with gphoto2 unpacked
   from the wheel in the tarball into an environment of its own (no pip, no internet), and starts
   it at boot like the plugin. `--usb` or `--no-usb` answer the question unasked. It is left out,
   with the reason, where it cannot go: a Python other than 3.11 on 64-bit ARM, Bespok3d's own
   copy of it, or a printer other than a U1 (for now: there the service would run as the Klipper
   user, who cannot open a USB camera without a udev rule).

`--yes` answers yes to every question.

The page is then at `http://<printer>/layer-intervalometer/`.

**After a firmware update** the write layer, the boot script and the nginx line are gone; your
settings and shot record are not. Run the installed copy again to put everything back:

```sh
python3 /userdata/layer-intervalometer/standalone/install.py
```

## On a Klipper printer with systemd

The same, with `sudo`, and the tarball in your home folder:

```sh
scp layer-intervalometer-<version>-standalone.tar.gz <you>@<printer>:~/
ssh <you>@<printer>
tar -xzf layer-intervalometer-<version>-standalone.tar.gz
sudo python3 layer-intervalometer-<version>-standalone/standalone/install.py
```

The service runs as the user that runs Klipper, restarts itself if it stops, and is listed in
Moonraker's allowed services (`moonraker.asvc`) the next time Moonraker starts.

## Updating

Run the installer from a newer tarball. It stops the service, replaces the code and starts it
again; the settings and the shot record stay.

## Uninstalling

```sh
python3 /userdata/layer-intervalometer/standalone/uninstall.py
```

On a Pi, `sudo python3 ~/layer-intervalometer/standalone/uninstall.py`. It stops the service and
removes the boot script or unit, the nginx line and the code, the park macro with its include
lines (restarting Klipper; not while a print runs), and the USB camera companion with its
environment and its log. The settings and the shot record stay unless
you add `--remove-data`. On a U1 it leaves the write layer on and the Wi-Fi kept as it is.
`S99input-event-daemon` is put back to its stock text, but its copy stays in the write layer,
so a comparison of the write layer with stock lists it as changed; a firmware update removes it.

## What the installer changes

| | Snapmaker U1 | Klipper printer with systemd |
| --- | --- | --- |
| Code | `/userdata/layer-intervalometer/` | `~/layer-intervalometer/` |
| Settings, shot record | `/userdata/layer-intervalometer/var/` | `~/printer_data/layer-intervalometer/` |
| Log | `/userdata/layer-intervalometer/var/layer-intervalometer.log` | `~/printer_data/logs/layer-intervalometer.log` |
| Start at boot | `/etc/init.d/S95layer-intervalometer`, started by one marked line at the top of the stock `/etc/init.d/S99input-event-daemon` | `/etc/systemd/system/layer-intervalometer.service` |
| Web page | one `include` line in the `fluidd` nginx site | one `include` line in the Mainsail or Fluidd nginx site |
| Park macro, after your yes | `layer-intervalometer-park.cfg` and its include in `printer.cfg` and the firmware's copy | `layer-intervalometer-park.cfg` and its include in `printer.cfg` |
| USB camera companion, after your yes | `/userdata/layer-intervalometer-usb/` (code, environment, log), `/etc/init.d/S95layer-intervalometer-usb`, and a second marked line in `S99input-event-daemon` | not yet |
| Other | the write layer and the kept Wi-Fi, after your yes | the name in `moonraker.asvc` |

The nginx line ends with `# layer-intervalometer, standalone install`, so it is easy to find. The
installer checks the changed site with `nginx -t` and puts it back if nginx refuses it.

## For developers

Build the tarball from the repo root; it lands in `dist/`:

```sh
python3 standalone/build_tarball.py
```

It packs `plugin/manifest.json` and `plugin/files`, the same files the `.b3` carries, with this
folder minus its tests. The installer reads the service's command from that manifest, so the two
installs run the same command. The tests in `tests/` build the real tarball and install it into
pretend printers under a temporary folder; nothing in them touches a real nginx or systemd.
