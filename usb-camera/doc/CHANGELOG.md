<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog: Layer Intervalometer, camera on USB

## 0.2.1

- Enable the CHDK driver in a private gPhoto profile and use synchronous capture when that
  driver is active. Verified on a Canon PowerShot ELPH 170 IS. Other drivers keep the existing
  shutter trigger, including when the driver-information query returns "unsupported".
- Log the returned filename once, including after a slow reply, without polling for a file event
  or firing again. The timeout log now says the camera has yet to confirm the shot.
- Preserve the driver setup error if closing the camera also fails. Regression tests cover
  that failure, native trigger fallback, private settings, and late file confirmation.

The changes above are Cameron Condry's (PR #1). Added before the release, from his logs:

- **A camera that left USB and came back is opened again before the next shot.** Switched off and
  on, its battery flat or unplugged, a camera comes back on a new USB port, and the next shot went
  through the old, dead connection: with CHDK that crashed the camera process (`double free or
  corruption`), so the first picture after each reconnect was lost. The companion now checks,
  before each shot, that the camera is still on the port it was opened on (gphoto2's detection,
  which never talks to the camera), and opens it again if not, leaving the old connection alone.
- **The companion waits up to 8 s for the camera to confirm a shot** (was 1.5 s), so a CHDK
  picture, confirmed once saved, counts as sent. Layer Intervalometer 0.3.4 waits 9 s for it. A
  camera that takes the trigger at once answers at once, as before.

## 0.2.0

**In the Bespok3d store now**, beside the plugin, on the Testing channel, as a public beta: install
it from the app's store. Numbered 0.2.0 with the plugin and the park macro, so the three that are
installed together read the same. The companion is unchanged since 0.1.1.

## 0.1.1

**The project is called Layer Intervalometer now, without the B3.** The package's source and
licence links point at its new repository, https://github.com/Mauker1/Layer_Intervalometer; the
old ones still work, GitHub forwards them. Nothing else changed.

## 0.1.0

The first release: the companion that lets the Layer Intervalometer plugin fire a camera plugged
into the printer's own USB, through gphoto2, with no box. Tested with a Canon EOS 1000D, a Nikon
D7000 and a Nikon D3100 on a computer, and the 1000D on a Snapmaker U1. The pictures stay on the
camera's card. Nothing changed since its last test build, 0.0.2.

The history before this release is in `CHANGELOG_DEV.md` in the repository.
