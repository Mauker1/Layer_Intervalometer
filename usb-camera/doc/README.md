<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Layer Intervalometer: camera on USB

A companion package of **Layer Intervalometer** (0.0.19 or later). It lets the printer take its
pictures with a camera plugged in by the camera's own USB cable, with no box.

On a stock Snapmaker U1, a Canon PowerShot ELPH 170 IS (firmware 1.00A, running CHDK) saved a JPEG
from Test shot and another during a print. Tried on a computer: Canon EOS 1000D (this package, 0.0.1). With
the gphoto2 tool alone, before this package existed: Nikon D3100 and Nikon D7000 too.

## How to use it

1. Install Layer Intervalometer and this package.
2. Plug the camera into the printer with its USB cable and switch it on. **Set manual focus if the camera supports it.** On autofocus a camera that cannot find focus (a dark room, a plain surface) holds
   the shot: a Nikon D7000 waited a whole minute before taking it, and every picture due in that
   minute was missed.
3. Open Layer Intervalometer's page: the box card says "Box found." with the board `usb-camera`
   and the output `usb`, and, with Layer Intervalometer 0.5.0 or newer, the camera's name once
   it is open ("none found" while it is not). Press **Test shot**: the camera takes a picture.

For the ELPH 170 IS setup above, boot the camera from its prepared CHDK card before connecting USB.
The companion enables the CHDK driver through its own gPhoto settings profile. Through CHDK the
camera answers once the picture is saved, about 4.5 to 6 s, and the companion waits up to 8 s for
it (Layer Intervalometer 0.3.4 or newer waits 9 s), so the picture counts as sent. A picture saved
later still counts as missed, though it is on the card: the companion's log names each file. If
the page says `gphoto2-6`, the camera was started without CHDK: start it from its CHDK card.
Through CHDK the page shows no small or whole picture (0.4.2 and Layer Intervalometer 0.6.4 or
newer say so): the camera library loses track of each new picture, so only the first one after
opening could be read. The pictures are on the camera's card as usual.

If the camera is switched off and on, or unplugged and plugged in again, the companion notices
within a few seconds, or before the next shot at the latest, and opens it again. A camera that
goes to sleep leaves USB too, and reads as "none found" until it wakes: give it a long auto power
off.

With a box plugged in too, both fire on every shot, with Layer Intervalometer 0.4.0 or newer;
switch off "Camera on USB" on its page to fire only the box. (With an older Layer
Intervalometer, the box is the one fired.)

## What it does

- It keeps the latest picture for Layer Intervalometer's page (0.5.0 or newer): the small copy
  each picture carries, read right after the shot, and the latest shot's whole JPEG when the page
  asks, between prints. A camera saving RAW alone has no JPEG to show, and a camera on CHDK sends
  none (0.4.2).
- It looks for a camera every few seconds, and checks every few seconds that an open one is still
  on its USB port, through gphoto2, which knows a very long list of
  cameras (the gphoto project lists them). It only opens a camera gphoto2 lists on a USB port,
  never a serial device, so the printer's own boards are never opened. With several cameras, the
  first one listed.
- When the camera has the setting (Canon cameras do), it is told to keep pictures on its card.
  Nothing else on the camera is changed.
- It answers Layer Intervalometer on a local socket, `/tmp/layer-intervalometer-usb.sock`, as a
  box does. For each shot the page says "usb: sent" when the camera took the trigger; that is
  not yet proof the picture is on the card. The package's log says which shot became which file.
- A camera with no card still takes the picture, and loses it. Since 0.4.1 the companion notices
  this from where the first picture lands, and Layer Intervalometer 0.6.1 or newer says so on its
  Camera on USB row and counts each shot after that one as missed. Put the card back in.
- What else the page can say: no camera is connected; the camera was still busy with the shot
  before; the camera had not confirmed the shot by the deadline (it is left to finish); or an error with
  gphoto2's number, after which the camera is let go and looked for again.
- The camera runs in a process of its own. If the camera library crashes, the page says the
  camera crashed for that shot, the process is started again within a few seconds, and the next
  shot goes through. Between shots the camera is left alone.
- It counts the faults it got past since it started: the camera process ending on its own, and any
  error it caught and went on after. Layer Intervalometer 0.6.0 or newer shows them on its Faults
  card, beside the box's, each with its traceback when there is one.

## Good to know

- Some camera makers advise against connecting a camera through a USB hub. On a Snapmaker U1 the
  printer's USB ports sit behind its own hub. The ELPH 170 IS test above used that connection.
- A camera may fall asleep on USB, and its battery runs down while it is held awake. Mains power
  for the camera is a good idea for long prints. Neither has been measured yet.
- It restarts nothing when installed: no Klipper, Moonraker or web server restart.

## Licences

This package is AGPL-3.0-or-later. It ships gphoto2's Python binding as an unmodified wheel
(LGPL-3.0-or-later), which carries libgphoto2 (LGPL-2.1-or-later), in a virtual environment of its
own.
