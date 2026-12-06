<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog

## 0.2.0

**Layer Intervalometer is in the Bespok3d store now**, on the Testing channel, as a public beta.
Install it from the app's store, and the app offers each new version as it comes out; the park
macro and the camera on USB are listed beside it, at the same version. Before, the signed `.b3`
came from the repository's releases, and the app refused it when dragged onto its window, because
it could not tell where a file dropped on it came from. The plugin itself is unchanged since 0.1.2.

## 0.1.2

**The video tool has its home on my site now:**
https://mauker.com.br/tools/timelapse-video-maker/. The page's "Make the video" link opens it
there. It is the same tool, copied from this repository; the copy at
https://mauker1.github.io/Layer_Intervalometer/ stays up, so 0.1.1's link keeps working. Nothing
else changed.

## 0.1.1

**The project is called Layer Intervalometer now, without the B3.** Its repository moved to
https://github.com/Mauker1/Layer_Intervalometer, and the video tool to
https://mauker1.github.io/Layer_Intervalometer/. The page's "Make the video" link and the source
and licence links point there. Links to the old addresses still work: GitHub forwards the
repository's, and the old video tool address forwards to the new one. Nothing else changed.

## 0.1.0

The first release. Layer Intervalometer makes your own camera take the timelapse of a print: at
each layer the printer tells a small box on a USB cable, and the box presses the camera's shutter,
by cable, by infrared, by a servo on the shutter button, or through a phone over Bluetooth. A camera
on the printer's USB works too, with the companion package and no box.

- **A picture every layer, every few layers, every few seconds, or as many as a video of the length
  you choose needs**, plus the empty bed at the start and the finished print at the end.
- **Parked pictures:** with the park macro package, the head moves out of the camera's way for each
  picture and comes back.
- **A free-running timer** for timelapses of anything at the bench, printing or not.
- **A record of every print:** the pictures asked for, sent and missed, each miss with its reason,
  kept across restarts, and the faults the box got past, with their tracebacks.
- **Its own page**, cards on a computer and one column with a big Test shot button on a phone, with
  guides for each way of firing and a link to the video tool, which makes the video on your own
  computer.
- **Safe beside a printing printer:** it reads how the print is going, sends the printer nothing
  but the values of its own park macro, never opens one of the printer's own serial links, and does
  nothing at all with no box plugged in.

**Parked pictures on very short layers.** With park macro 0.1.0, the macro sets its own next park
each time it parks, so every due layer is parked however short it is. Before, the plugin armed one
park at a time, and on layers shorter than it took to take a picture and arm the next park, layers
went by without one: the last 21 layers of a 449-layer test print. The macro stops parking by
itself if the plugin stops answering, and with an older park macro the page says to update it. A
park the head makes and returns from without a picture is now counted as missed on its own.

The history before this release is in `CHANGELOG_DEV.md` in the repository.
