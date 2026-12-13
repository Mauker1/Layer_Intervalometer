<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog: Layer Intervalometer, camera on USB

## 0.4.2

**A camera on CHDK no longer sends a picture that turns out to be the first one.** Through CHDK,
the camera library loses track of each new picture right after taking it, so only the first one
after the camera is opened could be read, and every later read failed with `gphoto2-108`: the
page kept showing the print's first shot while the camera took twenty more, and "Show the whole
picture" failed. The pictures themselves were always on the card. Now the companion asks a CHDK
camera for no pictures at all, answers "Show the whole picture" with `chdk-no-pictures`, and says
so to a new question, `sends-pictures`, so Layer Intervalometer 0.6.4 can say on its page that this
camera's pictures are on its card. The fix in the camera library itself has been offered to the
gphoto project; once a release carrying it is in this package, CHDK cameras can send pictures
again.

## 0.4.1

**A camera with no card is noticed.** A camera with its card left out still takes the picture,
keeps it in its own memory (`//capt0000.cr2` on a 1000D) and loses it, and the companion answered
every such shot `ok`. Now a file arriving outside a card's folders marks the camera as having no
card: shots answer `no-card`, which Layer Intervalometer 0.6.1 counts as missed, the new `card`
request answers `card no`, and the log says so once. A file arriving on a card again clears it.
The camera is still fired, so a card put back is seen at the next shot. No thumbnail is read from
the camera's own memory.

## 0.4.0

**Its faults, on Layer Intervalometer's page.** The companion now counts the faults it got past
since it started, and answers `faults` and `fault-trace` as a box does, so Layer Intervalometer
0.6.0 keeps them in the same history as the box's and shows both on its Faults card. A fault is
one of two things: the camera process ending without being asked to, which is how a crash inside
the camera library shows (with its exit code and the signal that ended it), or an error the
companion caught and went on after (with its traceback). A shot the camera refused is not a
fault: it is that shot's miss, as before.

**An error between shots no longer stops the camera for good.** One raised while looking for the
camera, reading its events after a shot or keeping a thumbnail ended the thread that owns the
camera, and every shot after it went unanswered until the companion was restarted. Now it is
counted as a fault and the next round goes on.

## 0.3.0

**Layer Intervalometer's page can now say whether a camera is plugged in.** Before, nothing could
tell until a shot: the page said to take a test shot and see. The companion now checks every few
seconds, between shots, that the camera is still on its USB port, and answers a new question,
`camera`, with the camera's name or "none". Layer Intervalometer 0.5.0 asks it and names the
camera on the box card, or says none is found, so a camera switched off, gone to sleep or
unplugged shows within seconds rather than as a missed picture. The check is gphoto2's own
detection, which lists the USB devices and never talks to the camera; nothing is checked in the
few seconds after a shot. An older Layer Intervalometer never asks, and nothing changes for it.

**The latest picture, for Layer Intervalometer's page.** Right after each shot the companion reads
the new picture's thumbnail off the camera (the small copy a camera keeps inside each file) and
keeps it in `/tmp/layer-intervalometer-usb-pictures`, once the shot has been answered, so it
never holds a shot up. Asked `picture`, it reads the latest shot's whole JPEG off the card and
keeps that too. Layer Intervalometer 0.5.0 shows both. Reading a file changes nothing on the
camera; a thumbnail that cannot be read costs the thumbnail alone.

The store description no longer says a box comes first: since Layer Intervalometer 0.4.0 a box
and a camera on USB fire together.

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
