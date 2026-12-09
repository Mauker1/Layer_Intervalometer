<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog

## 0.3.3

**Parked pictures work with mainline OrcaSlicer too, with the same slicer line.** Slicers call
the park macro at the same moment, between two layers, but number the call differently: Snapmaker
Orca with the layer about to start, mainline OrcaSlicer with the layer just printed, and with no
call before the first layer. The plugin armed the park by the printer's layer number, which
matched Snapmaker Orca only, so in a mainline OrcaSlicer file every park was given up and the
picture taken where the head was (with `LAYER={layer_num + 1}`, every park but the first). With
layer-intervalometer-park 0.3.3, which notes each call, the plugin arms for the next call
instead, so `LI_PARK_SHOT LAYER={layer_num}` parks at every due layer in both slicers. With an
older park macro nothing changes. When the slicer line is missing, the picture is now taken one
layer later than before, because a mainline file's park can come at the end of the next layer.
In a mainline file the top layer's own call comes just before the End G-code's, so on the top
layer the macro is set to park both: with pictures every 2 layers or more it would otherwise have
armed itself past the end, and the end frame would have been taken where the head was.

## 0.3.2

**Parking for the U1's own timelapse, as 0.3.0 described, now with the head at the spot in its
frames.** Neither 0.3.0 nor 0.3.1 was published: on the test prints the built-in frames still
showed the head away from the spot, because during a print the U1's camera shows the head as it
was up to about a second earlier. The fix is in layer-intervalometer-park 0.3.2, which holds the
head at the spot for 1.5 s before each built-in frame; use the two together. The plan card's cost
is now about 4.5 s a layer, so about 23 minutes on 300 layers, and it asks for park 0.3.2 or newer.

## 0.3.1

**Parking for the U1's own timelapse, as 0.3.0 described, now with the head at rest in its
frames.** 0.3.0 was never published: on the first test print the built-in frames still showed the
head moving, because the U1's camera shows it a little late. The fix is in
layer-intervalometer-park 0.3.1, which waits 0.6 s before each built-in frame; use the two
together. The plan card's cost is now about 3.5 s a layer, so about 18 minutes on 300 layers, and
it asks for park 0.3.1 or newer.

## 0.3.0

- Report gphoto2 error `-6` as an unsupported shutter command. The USB setup guide now points
  ELPH 170 IS users to the tested CHDK configuration.
- For a slow shot, advise checking the card before retrying. A filename returned after the
  deadline can confirm a saved JPEG while the page still counts the request as missed.
  Page tests cover both messages.

**The U1's own timelapse can be parked too.** With layer-intervalometer-park 0.3.0 and "Move the
head out of the way for each picture" on, a print with the U1's built-in timelapse on now parks
the head at every layer for the built-in camera's frame, not only on the layers your camera takes,
so the built-in video shows the head at the same spot in every frame instead of wherever it
happened to be. Your camera still fires only on its own layers. Asked for by a tester, and wanted
for every U1 owner, box or no box. The plan card says when this is happening and what it costs:
about 3 s a layer, so about 15 minutes on 300 layers. Take the stock `TIMELAPSE_TAKE_FRAME` out of
the slicer's Before layer change G-code (GUIDE section 9). With parking off, the built-in video is
as it was. On any other printer nothing changes.

## 0.2.1

**A box plugged in now takes over from the camera on USB at once.** With the USB camera package
installed, 0.2.0 kept whichever it found first: a box plugged in after the page showed
`usb-camera` was ignored until the printer was restarted or the package removed, and every shot
went to the USB camera, or was missed as "no camera" with none plugged in. Now the plugin keeps
greeting the serial ports while it holds the USB camera, and a box that answers takes its place
within a few seconds. A device that answers but is not a box changes nothing, and it is greeted
again only every half minute, so a shot never waits behind it.

**A USB camera that cannot be fired is said so plainly.** Some cameras, many compacts among them,
show up over USB but refuse to take a picture when asked. The page said "the box hit an error
firing it (gphoto2-6)", with no box involved. It now says the camera does not take a picture when
asked over USB and needs a box instead; any other error on the USB camera is the camera's, not the
box's.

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
