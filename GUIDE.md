<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Layer Intervalometer: user guide

Layer Intervalometer makes your own camera take the timelapse of a 3D print. The printer tells a
small box when a layer is done, and the box presses the camera's shutter: by cable, by infrared,
by a servo on the shutter button, or through a phone over Bluetooth. A camera on the printer's
USB works too, with no box at all.

This guide takes you from parts on the bench to a finished video. Where a fact was measured on
one camera or one printer, it says which. For anything this guide does not cover, the plugin's
own page has guides for each way of firing, and [DESIGN.md](DESIGN.md) has the full record.

![Four pictures from one print: the empty bed, the Christmas tree a third of the way up and two thirds up with its prime tower beside it, and the finished tree with its gold star](images/tree-frames.jpg)

*From one print of 449 layers in four colours: the empty bed, two moments on the way, and the
finished tree. The head moved to the back for every picture (section 9). Nikon D3100 on the shutter
cable, Snapmaker U1.*

Layer Intervalometer is free, and made in spare time. If it gave you a timelapse you like, you can
buy me a coffee:

[![Support Layer Intervalometer on Ko-fi](video-tool/kofi-button.svg)](https://ko-fi.com/A623L7G)

## Contents

1. [What it does](#1-what-it-does)
2. [What you need](#2-what-you-need)
3. [Build the box](#3-build-the-box)
4. [Put the firmware on the box](#4-put-the-firmware-on-the-box)
5. [Install the plugin](#5-install-the-plugin)
6. [Set up your camera](#6-set-up-your-camera)
7. [Each way of firing](#7-each-way-of-firing)
8. [Use it](#8-use-it)
9. [Move the head out of the way (parked pictures)](#9-move-the-head-out-of-the-way-parked-pictures)
10. [Make the video](#10-make-the-video)
11. [Troubleshooting](#11-troubleshooting)
12. [Tested hardware](#12-tested-hardware)
13. [Support the project](#13-support-the-project)

## 1. What it does

- **One picture per layer**, every N layers, every few seconds, or as many as a video of the
  length you choose needs. Plus the empty bed at the start and the finished print at the end.
- **Parked pictures:** the head can move out of the way for each picture, so every frame shows
  the part and not the nozzle on top of it.
- **A free-running timer**, started and stopped from the page, for timelapses of anything at the
  bench, printing or not.
- **A record of every print:** the shots asked for, sent and missed, each miss with its reason.
- **Two parts:** the **plugin** runs on the printer and follows the print; the **box** is a small
  board on a USB cable that fires the camera. They share a few lines of text over USB, nothing
  more.
- **No box needed for a webcam** (since plugin 0.7.0): the plugin reads a USB webcam itself and
  keeps its pictures on the printer, a folder per print, ready to download (section 7.6). A
  camera on your network with a snapshot address, and since plugin 0.8.0 a UniFi Protect camera or
  any camera Home Assistant shows, take the pictures the same way.
- **Safe by design:** the plugin reads the print's progress and never sends the printer a command, except, when parked pictures are on, the values of its own park macro. It never opens one of the printer's own serial links or cameras, and never takes a webcam another program is streaming. With nothing to fire it does nothing.

![How the parts fit together: Klipper and Moonraker tell the plugin how the print is going; the plugin tells the box, over USB, when to take a picture; the box fires the camera by cable, infrared, servo or a phone over Bluetooth. A camera on the printer's USB is released by the USB camera companion instead, with no box.](images/how-it-fits.svg)

## 2. What you need

**A printer**, any of:

- A Snapmaker U1 with [Bespok3d](https://github.com/Bespok3d) (the easiest way).
- A Snapmaker U1 on stock firmware, without Bespok3d.
- A Klipper printer with Moonraker on a Raspberry Pi or similar, Klipper running as a systemd
  service (a KIAUH install, for example). Tested on an Ender 2 Pro with Mainsail.

**A box**, one of:

- **The carrier board (recommended):** a Seeed XIAO ESP32-C3 on our own board, with the shutter cable jack, an infrared light, a servo header, a button and a status light. Built on our printed board (section 3.5) or on a 4 x 6 cm perfboard (section 3).
- **A bare ESP32-S3 or ESP32-C5 dev board:** Bluetooth to a phone only, no soldering.
- **No box**, for a camera on the printer's USB (section 7.5) or a webcam (section 7.6).

**For the camera**, any that fits:

- **A shutter release cable** with a 2.5 mm stereo plug on the box's end and your camera's own
  plug on the other (for a Nikon D7000, an MC-DC2 type cable).
- **An infrared remote mode** on the camera (Nikon tested; Canon, Pentax and Sony codes are sent but not yet tried on a camera).
- **A small hobby servo** for a camera with neither (an MG90S was tested).
- **A phone** whose camera app takes a picture on volume up (tested: Samsung Galaxy S23 Ultra, iPhone 17 PM).
- **The camera's own USB cable**, for a camera `gphoto2` can release (section 7.5).
- **A USB webcam**, or a camera on your network that gives a picture at a snapshot address
  (section 7.6).

**Tools:** a soldering iron, a multimeter, and a computer with Python for the box's firmware.

## 3. Build the box

The full build, with the drawing of every hole and wire, is [hardware/carrier-board-xiao-c3.md](hardware/carrier-board-xiao-c3.md). This section is the overview.

### 3.1 What is on the board

| Output | XIAO pad | How |
| --- | --- | --- |
| Shutter (jack tip) | D1 | 330 ohm into a PC817 optocoupler that closes tip to sleeve |
| Focus (jack ring) | D2 | the same, closing ring to sleeve |
| Infrared light | D3 | a 2N2222A switching a TSAL6200 infrared LED from 5 V through 36 ohm |
| Status light | D4 | an addressable LED (or a 12-LED ring), its 5 V through a 1N4007 |
| Button | D5 | to ground; fires everything the box has, as a test |
| Servo | D10 | signal, 5 V and ground on a 3-pin header, 100 uF across |

![The carrier board's circuit: the shutter and focus lines through two PC817 optocouplers, the infrared LED switched by a 2N2222A, the button, the servo header, and the status light through DR1](hardware/carrier-board-xiao-c3-circuit.svg)

The camera side is **isolated**: the jack's sleeve only meets the two optocouplers, never the box's ground, so the camera's own supply never meets the printer's USB. Pull-downs on the cable and servo pins keep anything from firing while the board starts.

### 3.2 Parts (BOM)

| Part                                                               | Qty |
| ------------------------------------------------------------------ | --- |
| Seeed XIAO ESP32-C3, on two 1 x 7 female headers (2.54 mm)         | 1   |
| PC817 optocoupler (DIP-4)                                          | 2   |
| Resistors, 1/4 W: 330 ohm x 3, 10 kohm x 3, 1 kohm x 2, 36 ohm x 1 | 9   |
| 2N2222A NPN transistor (TO-92)                                     | 1   |
| TSAL6200 infrared LED, 940 nm                                      | 1   |
| 6 x 6 mm push button                                               | 1   |
| 2.5 mm stereo jack, 3 lugs                                         | 1   |
| 3-pin header, 2.54 mm, right-angle (servo)                         | 1   |
| JST XH 4-pin header (for a ring), or a 5 mm addressable LED        | 1   |
| 1N4007 diode                                                       | 1   |
| 100 uF electrolytic capacitor, 10 V or more                        | 1   |
| Perfboard, 4 x 6 cm (14 x 20 holes), wires                         | 1   |

Where each part goes on the 4 x 6 cm perfboard, seen from the parts side, with every wire on the back drawn by its net (the hole-by-hole list is in [hardware/carrier-board-xiao-c3.md](hardware/carrier-board-xiao-c3.md)):

![The carrier board laid out on a 14 x 20 hole perfboard, with each wire coloured by its net](hardware/carrier-board-xiao-c3-perfboard-4x6.svg)

<p align="center"><img src="images/carrier-perfboard-built-parts-side.jpg" width="360" alt="The built perfboard box from the parts side: the XIAO ESP32-C3 at the bottom left with its USB-C cable, the button, the two optocouplers, the infrared light on the right edge and the 2.5 mm jack with its shutter cable"> <img src="images/carrier-perfboard-built-back.jpg" width="360" alt="The back of the same perfboard: solder bridges joining the holes along each net and two orange wires where a bridge would cross another"></p>

### 3.3 Before you solder

Check these against **your** parts, because makers differ:

1. The XIAO's pad names, against the card that came with it.
2. The 2N2222A's legs (E, B, C), against its datasheet or with the meter's diode test.
3. The PC817's pin 1, marked by the dot.
4. The jack's tip, ring and sleeve, found with the meter and a plug.
5. The ring's plug order, if you use a ring.
6. The capacitor's stripe (minus) and the diode's band (toward the light's 5 V pin).

### 3.4 After you solder, before you plug in

Check with the meter: 
- 5 V to ground not shorted;
- The jack's tip and ring open to its sleeve; none of tip, ring or sleeve joined to the box's ground;
- D1, D2 and D10 each about 10 kohm to ground; D5 to ground closed only while the button is pressed. 

**Keep the camera unplugged until the box's firmware is running.**

### 3.5 The printed carrier board

The same circuit as a printed board, so the box takes an afternoon of soldering instead of a
weekend of wiring. **Version 1 is built and tested:** on the first board, the test button fired a
camera on the shutter cable, the infrared light and the servo, and a 12-LED ring showed every
state of the box. The firmware is the same as the perfboard's (`xiao-c3-carrier`).

<p align="center"><img src="images/carrier-pcb-v1-built.jpg" width="360" alt="The first printed carrier board, built: the XIAO ESP32-C3 on its sockets at the top with its USB-C port past the edge, the 2.5 mm jack and the infrared light on the left edge, the servo header on the right, the two optocouplers and the test button in the middle, and the three holes for a ring on a 3-pin header at the bottom"> <img src="images/carrier-pcb-v1-built-back.jpg" width="360" alt="The back of the same board after washing off the flux: every joint small and shiny, no bridges, and the holes that stay empty (LED1, the button's spare holes, one at the end of each socket row) open"></p>

*The first board, built and tested: the parts side, and the back after washing.*

#### Parts

The parts of section 3.2, without the perfboard and the wires. Two differences:

- **The status light:** either a 5 mm addressable LED in LED1 (the PL9823-F5's pin order; check
  yours, makers differ), or a ring of lights on J3's three holes (data, 5 V, ground, as marked beside them).
  A 3-pin header with jumper wires to the ring's plug works. Not both.
- **The button:** two or four legs; the extra holes stay empty.

#### Solder in this order

Lowest parts first, so the board lies flat on the bench for each one:

1. The resistors, flat on the board: R1, R2, R9 330 ohm; R6, R7, R8 10 kohm; R3, R4 1 kohm; R5 36 ohm.
2. DR1 (1N4007), its band on the side marked **K**.
3. U1 and U2 (PC817), each dot at the notch of its outline. Solder them straight in; no socket.
4. Q1 (2N2222A), its flat face on the flat side of the outline. Check its legs first (section 3.3).
5. IR1, bent over so it points out past the board's edge, its short leg (cathode) in the square pad.
6. SW1, the button.
7. C1, its stripe (minus) away from the **+**.
8. J3 (if you use a ring), J2 (the right-angle header, pins out past the edge), then J1 (the jack).
9. The XIAO's sockets last: push them onto the XIAO, put it in the holes with its USB toward the
   edge marked **USB**, and solder them that way so they line up. The holes take 1 x 7 or 1 x 8
   sockets; with 1 x 7, one hole at the end of each row stays empty.

Then look at the back: no solder bridging two pads, above all along the socket rows and the
PC817 legs. Wash off the flux with isopropyl alcohol.

#### Before you plug in

The checks of section 3.4 hold here too. Then, with the XIAO in and the camera unplugged: plug in
USB, put the firmware on (section 4), and press the button. The infrared light flashes (a phone's
camera shows it), the servo moves, and the status light flashes white. Then plug in the camera's
cable and press again: it takes a picture.

<p align="center"><img src="images/carrier-pcb-v1-3d.jpg" width="420" alt="Version 1 of the printed carrier board in 3D, with every part in place: the XIAO on its sockets at the top, the jack and the infrared light on the left edge, the servo header on the right"></p>

*Version 1 in 3D, from its KiCad project. The real boards are black, and the lights are drawn with
stand-in colours.*

![Version 1 of the printed carrier board, rendered from the files sent to be made: the parts side on the left, the back on the right](images/carrier-pcb-v1.png)

*The same board as it is being made, from the files sent to PCBWay: the parts side and the back.*

- **40 x 60 mm, two layers, through-hole parts only**, with an M3 hole in each corner: the same size and parts as the perfboard, and the same firmware (`xiao-c3-carrier`).
- **The XIAO on sockets**, so it comes off for reuse. The holes take 1 x 7 or 1 x 8 sockets.
- **The status light on the board** (a 5 mm addressable LED), with three holes beside it for a ring
  of lights instead.
- **The jack and the infrared light at one edge, the servo header at the other**, the USB at the
  top.
- The KiCad project, the Gerbers and the parts' own footprints are in [hardware/kicad/](hardware/kicad/).

<p align="center"><a href="https://www.pcbway.com/"><img src="images/pcbway-logo.svg" width="200" alt="PCBWay"></a></p>

[PCBWay](https://www.pcbway.com/) makes the boards and sponsors their manufacturing. The
sponsorship covers the boards only. Thank you, PCBWay!

## 4. Put the firmware on the box

The box runs MicroPython 1.29 and the box program, copied as bytecode. The commands, with their reasons, are in [firmware/README.md](firmware/README.md); in short:

1. Install `esptool`, `mpremote` and `mpy-cross` 1.29 on your computer: 
   (`pipx install "mpy-cross==1.29.*"`).
2. Flash MicroPython for your board (for the XIAO ESP32-C3, the `ESP32_GENERIC_C3` build, at
   offset 0).
3. Build the box program from the repo root:

   ```sh
   bash firmware/build-box.sh
   ```

4. Copy it to the board, then `main.py`, which starts it at every power-up (`PORTNAME` is the
   board's serial port, `/dev/cu.usbmodem...` on a Mac):

   ```sh
   mpremote connect PORTNAME cp firmware/build/box/*.mpy :
   mpremote connect PORTNAME cp firmware/build/box/main.py :main.py
   ```

5. Tell the box which board it is on, in a one-line `board.txt`: `xiao-c3-carrier` for the
   carrier board, `esp32-s3` or `esp32-c5` for a dev board.

   ```sh
   echo xiao-c3-carrier > /tmp/board.txt
   mpremote connect PORTNAME cp /tmp/board.txt :board.txt
   ```

6. Unplug the box and plug it back in. On the carrier board the status light shows yellow while
   it starts, blue when it is ready, and green with a phone connected. Pressing its button fires
   every output once and flashes the light white.

**Updating the firmware later:** unplug the box from the printer and plug it into your computer.
On a Mac, `ls /dev/cu.usbmodem*` shows its port (`/dev/cu.usbmodem101`, say). Build the new
program (step 3), then:

1. A running box ignores Ctrl-C after its first 5 seconds, so ask it to stop first:

   ```sh
   printf 'exit-to-prompt\n' > PORTNAME
   ```

2. Remove the program's old source files: a `.py` on the board is loaded before the new bytecode
   of the same name. This keeps `main.py`, `board.txt` and the phone pairing:

   ```sh
   mpremote connect PORTNAME exec "import os; [os.remove(name) for name in os.listdir() if name.endswith('.py') and name != 'main.py']"
   ```

3. Firmware older than 0.6.1 kept its faults in a file; once read, it can go:

   ```sh
   mpremote connect PORTNAME cat :faults.txt
   mpremote connect PORTNAME rm :faults.txt
   ```

4. Copy the new program as in step 4, then plug the box back into the printer. Its card on the
   page shows the new firmware version.

## 5. Install the plugin

### 5.1 With Bespok3d (Snapmaker U1)

Install **Layer Intervalometer** from the Bespok3d app's store (it is on the Testing channel, a
public beta, from 0.2.0). Since 0.10.0 installing restarts Moonraker, so do it between prints. For parked pictures also install **layer-intervalometer-park** (it restarts Klipper once,
so not during a print). For a camera on USB, also install **layer-intervalometer-usb**.

### 5.2 Without Bespok3d

A small installer, run on the printer over SSH, places the same service and page. It works on a
stock Snapmaker U1 and on a Klipper printer with systemd, and asks before anything it changes
(on a U1, turning on the write layer that keeps the change after a reboot). The steps are in
[standalone/README.md](standalone/README.md). The installer also offers the park macro, and on a
U1 the USB camera companion (since 0.4.2), so the standalone install has what the Bespok3d store
has.

### 5.3 The page

Open **Layer intervalometer** in the Bespok3d app, or `http://<printer>/layer-intervalometer/`.
It asks for the same login as the rest of the printer's web interface. On a computer it is a set
of cards; on a phone one column with a large **Test shot** button.

![The plugin's page on a computer, during a print: the shots asked, sent and missed, the box found with its outputs, and the plan](images/page-desktop.png)

<p align="center"><img src="images/page-phone.png" width="300" alt="The plugin's page on a phone: the large Test shot button, the Take pictures switch, the print, and the plan"></p>

*Shown with a pretend print and box, so no real names or addresses appear.*

## 6. Set up your camera

These are what makes a long timelapse come out right on any camera:

- **Manual focus.** Focus once on the bed, then switch the lens to M. On autofocus a camera that
  cannot find focus can hold or lose a shot, and the box still reports it sent (measured on a Nikon D7000: one shot held for a minute on USB, in the dark).
- **Manual exposure and a fixed white balance**, so the frames do not flicker.
- **Image review and live view off**, which also saves battery.
- **Power for the whole print:** a full battery or a mains adapter. With default settings, it's about one shot per layer: a 450-layer print is 450 shots. Keep a spare battery charged.
- **JPEG, or raw and JPEG together.** The video tool reads JPEG and the raw files of Nikon (NEF),
  Canon (CR2, CR3), Olympus and OM System (ORF) and Sony (ARW); ffmpeg reads JPEG. Other raw files
  (DNG and the like) need converting first (section 10).
- **A card with room**, and its write lock off.
- **Auto power off as long as it goes.** On a Nikon D7000 the cable's focus line wakes the camera even after hours idle.
- **Steady light:** a lamp beats a window, whose light changes over a long print.

For your own camera, its manual says which plug its remote cable takes, whether a half-press
wakes it, whether it refuses to fire without focus, how long until it sleeps, and whether a
remote mode blocks the cable.

## 7. Each way of firing

The box card on the page lists the ways your box can fire, each linked to its guide. Under
"**What fires on each shot**" you switch each one on or off and save; every shot then carries that
choice, the test shot included. The box's own button always fires everything, as a test of the
board.

### 7.1 Shutter cable

- Plug the cable into the box's 2.5 mm jack and the camera's remote socket.
- The box closes focus first, for 0.2 s, then the shutter. Focus also wakes a sleeping camera.
- Tested cameras: Nikon D7000, Nikon D3100, Canon EOS 1000D (Rebel XS).

<p align="center"><img src="images/box-shutter-cable-on-camera.jpg" width="480" alt="The box on its USB cable, its shutter cable running from the 2.5 mm jack to the remote socket of a Nikon D7000 on a tripod"></p>

<table>
  <tr><th align="center">Issue</th><th align="center">Steps</th></tr>
  <tr>
    <td align="center" valign="middle">Nothing fires</td>
    <td valign="middle"><ul>
      <li>Push both plugs fully home.</li>
      <li>Check the camera is on and not in a menu.</li>
      <li>Try manual focus.</li>
    </ul></td>
  </tr>
</table>

### 7.2 Infrared

- Put the camera in its remote release mode, and set its remote wait to the longest it offers.
- Aim the light at the camera's infrared receiver. A Nikon D7000 fired up to 3.8 m, front or rear
  receiver.
- Tick the codes to send: Nikon's, Canon's, Pentax's and Sony's, in the order you want. Only
  Nikon's has been tried on a camera so far, and many Canon bodies have no infrared receiver.
- On a Nikon D7000, infrared and the cable exclude each other: the camera is in remote mode or it is not. With the cable plugged in as well, its focus line brings remote mode back after a shot.

### 7.3 Servo

- For a camera with no cable socket and no infrared receiver: a small servo presses the camera's own shutter button.
- Plug it into the box's servo header (signal, 5 V, ground). It runs from the printer's USB, so
  keep it small and use a powered hub.
- It fires only once you tick **Servo**: the box cannot tell whether one is plugged in.
- Each shot turns the arm about 45 degrees, holds 0.2 s, and brings it back. Mount the servo so the arm rests just off the button and that turn presses it fully. A shot takes about a second.
- A servo mount is not part of this release yet.

### 7.4 Phone over Bluetooth

- **The phone pairs with the box, not with the printer**, so this needs a box
  (section 3 builds one). There is no app to install: the box acts as a Bluetooth shutter remote for the
  phone's own camera app.
- Pair once: in the phone's Bluetooth settings, choose **Layer shutter XX:YY** and the box's own
  letters (the box card says the exact name). The phone reconnects by itself after that.
- One phone at a time. Keep its camera app open and in front: the box presses volume up.

<p align="center"><img src="images/phone-on-mount.jpg" width="420" alt="A phone on a mount in front of a Snapmaker U1, its camera app open and framing the print head and the bed"> <img src="images/phone-bluetooth-list.jpg" width="207" alt="A phone's Bluetooth list with the box paired and connected as Layer shutter XX:YY, a pretend name in place of the box's own letters"></p>

- To pair another phone, press **Forget paired phones** on the box card, then remove the box from the old phone's Bluetooth list.

### 7.5 A camera on the printer's USB, with no box

- Install **layer-intervalometer-usb** and plug the camera into the printer by its own USB cable.
  The box card then shows the board `usb-camera` and the output `usb`.
- **The latest picture** (since plugin 0.5.0 with companion 0.3.0): the print card shows the
  camera's small copy of every picture as it is taken, during a print too, enough to see the head
  was out of the way. Between prints, **Show the whole picture** reads the latest shot's whole
  JPEG off the card, for framing the bed, and opens it in a card of its own under the first two;
  **Close** puts it away. Save JPEG, or RAW and JPEG: a RAW alone has no picture to show. A box
  cannot send pictures back, so only a camera on USB gets it. (Until plugin 0.6.0 both were on a
  "Latest picture" card of their own.)
- **No card in the camera** (since plugin 0.6.1 with companion 0.4.1): a camera with its card out
  still takes the picture, and loses it. After the first such shot the Camera on USB row says
  "no card: the pictures are not kept", and each shot after it counts as missed.
- **The box card names the camera** once the companion has it open, and says "none found" while
  it has none (since plugin 0.5.0 with companion 0.3.0; before, only a test shot could tell). A
  camera switched off or asleep leaves USB, so it reads as none within a few seconds: give it a
  long auto power off.
- It drives the camera through `gphoto2`, which knows a long list of cameras. Pictures stay on the camera's card.
- **Set the lens to manual focus** if the camera supports it.
- For a camera using an ordinary SD card, check that the write lock is off.
- **Not every camera can be fired over USB.** Many compacts show up but refuse to take a picture
  when asked (`gphoto2-6` on the page). Such a camera needs a box (cable, infrared or a servo on
  its shutter button), or, on many Canon compacts, CHDK (below). To check a camera on a computer
  with gphoto2 installed, run `gphoto2 --summary` and read its "Device Capabilities": "No Image
  Capture" means it cannot be fired over USB as it is. (`gphoto2 --abilities` is not enough: it
  lists "Image" under capture choices for any camera gphoto2 does not know by name.) On a Mac,
  quit the system's camera service first, or gphoto2 cannot claim the camera:
  `killall -9 ptpcamerad PTPCamera`.
- **Canon PowerShot ELPH 170 IS (IXUS 170):** reports "No Image Capture" and refuses with
  `gphoto2-6` as it comes, but fires over USB with CHDK: boot from the prepared card before
  connecting USB. See the [USB companion instructions](usb-camera/doc/README.md) for the tested
  setup. Through CHDK the page shows no small or whole picture (since plugin 0.6.4
  with companion 0.4.2 it says so): the camera library can read only the first one after the
  camera is opened. Every picture is on the camera's card as usual.
- **A box and the camera on USB fire together** (since plugin 0.4.0): with both plugged in, every
  shot fires both at once, and the box card says the companion is installed too. To fire only the
  box, switch off **Camera on USB** under "What fires on each shot". Unplugging either leaves the
  other firing. The page's park wait must cover the slower of the two (a CHDK camera needs about
  6 s). Before 0.4.0, a box plugged in took over from the camera on USB.
- Tested on a computer with a Canon EOS 1000D, a Nikon D7000 and a Nikon D3100; on a Snapmaker U1 with the 1000D, installed by hand.

### 7.6 A webcam (since plugin 0.7.0)

A USB webcam on the printer, or a camera on your network, takes the picture itself: no box needed.

#### Turn it on

1. Plug a USB webcam into the printer (or skip this for a network camera, below).
2. Tick **Webcam** under "What fires on each shot".
3. Press **Save the outputs**. The box card gets a **Webcam** row with the camera's name.

It takes no pictures until ticked, because they are kept on the printer and fill its disk: a 1080p
picture is about 300 KB, so a 450-layer print is about 140 MB.

**On a U1 with Camera HW Accel**, plug the webcam in *before* switching the printer on: Camera HW
Accel 0.1.11 starts a webcam's stream only at boot.

#### Where the pictures are kept

On the printer, one folder per print, named after its start and its file. Test shots go to
`test-shots`, the timer's pictures to a folder per day. Pictures are numbered `00001.jpg` up, in the
order taken. The print card shows the latest one.

The **Recent prints** card lists the folders under **Webcam pictures**, with their count and size:

| Button | What it does |
| --- | --- |
| **Make the video** | Opens the video tool in a new tab with the folder; nothing is uploaded (section 10) |
| **View** | Shows the pictures on the page; each opens whole in a new tab |
| **Download** | The folder as a zip |
| **Delete** | Deletes the folder, after a second press (not during a print) |
| **Clear all** | Deletes every folder, after a second press |

The second press is asked for a few seconds only: left alone, the button goes back to its first
words. A line above the folders says what they take and how much disk is left. Below 200 MB of free
disk nothing is kept, and the shot counts as missed (`disk-full`).

#### Where the picture comes from

Decided at every shot, and shown on the Webcam row:

- **Nothing streams the webcam:** the plugin reads one picture directly, at its best size up to 1080p.
- **Camera HW Accel or crowsnest streams it:** the stream is never taken away. The plugin asks that
  program for its snapshot instead, so the picture is the stream's size: raise crowsnest's
  resolution for a sharper timelapse.
- **Another program streams it:** the row names it, and every shot is missed until you choose a
  snapshot under **Webcam pictures from**, below the outputs.

**Webcam pictures from** offers the printer's own list of webcams, an address of your own, a UniFi
Protect camera or a camera in Home Assistant. Whatever you choose there is used for every shot, and
the webcam is not opened.

#### A camera on your network

It works when it gives **one JPEG at an address with no login**, for example:

- an ESP32-CAM's `/capture`;
- ustreamer's or mjpg-streamer's `?action=snapshot`;
- many IP cameras' snapshot address.

A stream address (RTSP, or an MJPEG stream) is not a picture: an `rtsp://` address is refused when
saved. Look for the camera's snapshot address instead, or give a stream-only camera one through a
bridge such as go2rtc, or through Home Assistant (below).

#### A UniFi Protect camera (since 0.8.0)

1. Under **Webcam pictures from**, choose **a UniFi Protect camera**.
2. Give the console's address: `https://` and its address on your network.
3. Press **Set one**, make an API key in Protect's settings (under **Integrations**), paste it and
   press **Save key**.
4. Pick the camera from the console's list, then **Save the outputs**.

Good to know:

- The key stays on the printer and is never shown again: the page only says one is set, with
  **Replace** and **Clear**.
- Leave **The console uses its own certificate** ticked, unless your console has a certificate your
  network trusts.
- Each shot asks for the best picture the camera gives. A G4 Bullet gives its whole picture
  (2688 x 1512). For a G3 Instant (640 x 360) and third-party cameras adopted into Protect, the
  console gives only its normal snapshot; the Webcam row says so, with the last picture's size.
- A picture from the console is at most about 0.7 s old, so parked pictures work with the park's
  usual wait.
- A miss saying the console could not get a picture (500) means Protect has none: check that the
  camera shows live in Protect.

#### A camera in Home Assistant (since 0.8.0)

Any camera Home Assistant shows works, and Home Assistant does the video decoding, not the printer.

1. Under **Webcam pictures from**, choose **a camera in Home Assistant**.
2. Give Home Assistant's address as you open it in a browser, port included:
   `http://homeassistant.local:8123`, or with no port on newer Home Assistant OS installs (port 80).
3. Press **Set one**. In Home Assistant, open your profile (your name at the bottom left), then
   **Security**, **Long-lived access tokens**, **Create token**. Paste it and press **Save key**.
   Best made as a user for the printers that is not an administrator.
4. Pick the camera from Home Assistant's list, then **Save the outputs**.

The token is kept like Protect's key: on the printer, never shown again. Each shot asks Home
Assistant once for the camera's picture (`/api/camera_proxy`), and how long that takes depends on
how Home Assistant gets it:

| The camera gives Home Assistant | Example | The picture | Park wait |
| --- | --- | --- | --- |
| A still picture | UniFi Protect's integration | At most about 0.5 s old, back in about 0.14 s (a G3 Instant) | The usual |
| Only a video stream | A Tapo C100 through Generic Camera | Fresh, but back after about 2.5 s | 3 to 3.5 s |

When the last picture took longer than the park's wait, the Webcam row says so, and which wait to
set.

#### Parked pictures

They work with every webcam source (section 9). Use plugin 0.7.2 or newer: Camera HW Accel's
snapshot answers the first ask after a quiet spell with a picture about two seconds old, so the
plugin asks twice and keeps the second. Tested on a U1 with a Logitech C920, through HW Accel and
opened by the plugin itself: every picture parked.

#### On the page

The **Webcam** guide in the Guides card has the same steps, and what each miss means.

## 8. Use it

1. **Find the box.** Plug it into the printer's USB. Within a few seconds the box card says
   **Box found**, with its board and firmware.
2. **Take a test shot** with the button at the top, and look at the camera. The page says what
   the box answered for each output.
3. **Answer the Next step card**: did your camera take it? It asks once per box.
4. **Choose the plan**:
   - a picture every N layers (1 is every layer);
   - a picture every so many seconds;
   - or a video of a chosen length: say how many seconds of video at how many frames a second, and the plugin spreads the pictures over each print's layers.
5. **Switch Take pictures on** (it starts off), and print.

Also on the plan card:

- **One more picture when the print is over**, however it ended. On unless you switch it off. This takes one extra picture when the print job finishes, or is cancelled.
- **Never two pictures closer than** a few seconds, for a camera that needs time to write.
- **The free-running timer**, on its own card: start it, and it takes a picture every interval
  until you stop it, or after the hours you set.

**The slicer must write layer numbers** for pictures by layer. Snapmaker Orca and Orca Slicer
do (`SET_PRINT_STATS_INFO`). If yours does not, the page says so: use pictures by time instead.

**What "sent" means:** the output did its part. Most cameras never answer back, so whether one
took the picture only the camera can show, and a camera switched off still counts as sent:

| Output | Sent means | What it cannot know |
| --- | --- | --- |
| Cable | the box closed the shutter circuit | whether the camera was on, awake or focused |
| Infrared | the code was sent | whether the camera saw it |
| Servo | the arm pressed and came back | whether the button gave |
| Phone over Bluetooth | the phone was sent the key | whether its camera app took the picture |
| Camera on USB | the camera took the trigger | that the file is on the card (the companion's log names it); since companion 0.4.1 a camera with no card is noticed after its first shot, and the rest count as missed |
| Camera on USB with CHDK | the camera saved the picture | (this one is a real confirmation) |

**The recent prints card** keeps, for each print, the shots asked for, sent and missed, each
miss with its reason, and how the print ended. It survives a restart. Since 0.4.0 it also counts
each output on its own, "servo 15 of 15, USB camera 13 of 15", and a shot one output missed
while another fired ("Missed by one output"): a shot counts as sent when any output fired, so a
second camera that keeps missing shows there. Since 0.4.2 the print card at the top shows the
same counts per output for the print being followed, so you need not scroll to see them. Once
that print is over they stay there, under "Last print", until the next print starts; since 0.6.1
**Clear** empties the card (the print stays under Recent prints), and a test shot clears it too.

**Faults**: a box keeps firing through a fault rather than stopping, and so does the USB camera
companion. With box firmware 0.6.1 or later, and companion 0.4.0 or later, the box card says on
each one's row how many faults it got past since it started, and the **Faults** card lists each
one with its traceback, marked Box or USB camera, kept on the printer. If you report a problem,
that card is what to copy into the report. (Until plugin 0.6.0 it was the "Box faults" card, for
the box alone.)

## 9. Move the head out of the way (parked pictures)

With parking on, at each layer picture the head lifts a little, moves out of the camera's way,
holds still for the picture, and goes straight on to where the next layer starts (or back to the
print first, if you choose).

<p align="center"><img src="images/parked-end-frame.jpg" width="640" alt="A parked picture: the head at the back of the bed, out of the way, and the finished part in the middle"></p>

*The finished part, parked: the head at the back, out of the camera's way.*

#### Set it up (once)

1. **Install the park macro:** **layer-intervalometer-park**, 0.1.0 or newer (or answer yes in the
   standalone installer). It restarts Klipper once, so not during a print.
2. **In the slicer's printer settings, in Timelapse G-code**, put this one line. Snapmaker Orca and
   mainline OrcaSlicer both have the field, and the line is the same in both:

   ```
   LI_PARK_SHOT LAYER={layer_num}
   ```

   <img src="images/slicer-timelapse-gcode.png" width="560" alt="Snapmaker Orca's Timelapse G-code field holding the one line LI_PARK_SHOT LAYER={layer_num}">

3. **For the finished print to be parked too**, put this line at the very top of **Machine end
   G-code**, before anything there moves the head or the bed:

   ```
   LI_PARK_SHOT LAYER={total_layer_count}
   ```

   <img src="images/slicer-machine-end-gcode.png" width="560" alt="Snapmaker Orca's Machine end G-code with LI_PARK_SHOT LAYER={total_layer_count} as its first line, above the printer's own end G-code">

4. **Slice again**, then switch on **Move the head out of the way for each picture** on the plan
   card.

The park's settings are on the plan card, and changing them never needs a reslice:

| Setting | Default |
| --- | --- |
| The spot (X and Y) | The back of the bed. On a Snapmaker U1, X 135.5 and Y 267 keeps clear of the tool docks |
| The lift | 2 mm |
| The wait at the spot | 1.5 s |
| After the picture | Straight on, to where the slicer takes the head next (since 0.9.1) |

#### Good to know

- **Keep the print sequence "by layer"** (the slicer's default). "By object" is not supported.
- **Each park adds a few seconds per layer:** on a U1 about 0.8 s out, the wait, and 0.8 s back.
  On a 450-layer print that is 15 to 30 minutes.
- **The empty bed is taken where the head is.**
- **Straight on or back to the print** (Layer Intervalometer 0.9.1 and park package 0.4.0). By
  default the head goes straight from the spot to where the next layer starts, without crossing
  the print first. On a print with a prime tower behind the part, that means straight to the
  tower, so ooze from the wait lands on the tower, not on the print: place the tower between the
  part and the spot. "Back to the print first" is the way it was before 0.9.1, for a slicer that
  prints again right after the Timelapse G-code without a travel first; Snapmaker Orca travels
  first. With an older park package the head always goes back first, and the plan card asks for
  the update.
- **For straight on, check the filament's Z hop type.** With "Slope", the slicer's first move after
  the park goes back to where the head left the print, and only then to the tower. In Snapmaker
  Orca, open the filament's settings, then **Setting Overrides**, and set **Z hop type** to
  **Spiral**. Do it for every filament in the print, then slice again. Some stock profiles come
  with "Slope", Snapmaker's PLA SnapSpeed among them. The filament's setting wins over the
  printer's; unticked, the printer's counts, where "Auto" and "Spiral" both work. Left on "Slope", the print and its pictures are
  fine, but the head passes over the print on its way, as it did before 0.9.1.
- **A spot near the edge goes back to the print.** Straight on, the slicer's own lift after the
  park circles around the spot, so a spot closer than 30 mm to the edge of what the head can
  reach gets "back to the print" instead, and the plan card says why. The default spot has room.
  The 30 mm covers a Z hop of up to about 5 mm with Orca's spiral at its usual 3 degree angle: with
  a bigger hop or a flatter "Traveling angle", choose "back to the print first".
- **Set the spot before the print.** Moved during a print, the new spot may not be used until the
  next one. If the spot still in use is too close to the edge, the head goes back to the print, and
  the plan card says so.
- **After the last picture the head stays at the spot** (park package 0.3.4 and newer), so the End
  G-code moves it away from there instead of back over the finished part.
- **A picture that cannot be parked is still taken**, where the head is, and the plan card says
  why: the macro missing, the slicer line missing, a spot out of reach, a Klipper restart.
- **Mainline OrcaSlicer** calls the line at the end of each layer, Snapmaker Orca at the start of
  the next; the park comes at the same moment either way. Mainline makes no call before the first
  layer, so its first parked picture shows the first layer printed.
- **Old versions:** with a park package older than 0.1.0, the shortest layers can pass without
  their picture (the plan card says so). Before Layer Intervalometer 0.3.3, mainline OrcaSlicer's
  parks were skipped: update both packages, and if you had changed the line to
  `{layer_num + 1}`, put it back to `{layer_num}` and slice again.

#### One colour: a sacrificial part for the ooze

A print with a prime tower behind it leaves its ooze on the tower. A print in one colour has no
tower, so a drop from the wait can land on the print. A simple block printed beside it takes the
tower's place:

<p align="center"><img src="images/sacrificial-part-printed.jpg" width="560" alt="A yellow cone and an open cube side by side on the bed: the cone is clean, and the ooze has built up along one corner of the cube, the one nearest the park spot"></p>

*The ooze stayed on the corner of the cube nearest the park spot. The cone is clean.*

1. **Add a block** as tall as the print, about 20 mm wide, between the print and the park spot (the
   back of the bed by default).
2. **Put it first in the object list.** In Snapmaker Orca, under **Process**, choose **Objects** and
   drag the block above the print.

   <img src="images/sacrificial-part-order.png" width="480" alt="Snapmaker Orca's object list: number 1, the object named Sacrificial part, above number 2, the object named Actual print">

3. **Make the slicer follow the list.** Back under **Global**, on the **Others** tab, under
   **Special mode**, set **Intra-layer order** to **As object list** (switch **Advanced** on if it
   is not there). The head then goes to the block first on every layer. On "Default" the slicer
   picks the order itself, by the shortest way between the parts.

   <img src="images/sacrificial-part-layer-order.png" width="480" alt="Snapmaker Orca's process settings, Global, the Others tab, Special mode: Intra-layer order set to As object list">

4. **Make it light**, if you like. With the block selected in the object list, these settings change
   it alone: 1 wall, no top layers, 2 bottom layers and 10% infill.

   <img src="images/sacrificial-part-settings.png" width="420" alt="The block's own settings in Snapmaker Orca: wall loops 1, top shell layers 0, bottom shell layers 2, sparse infill density 10%, sparse infill pattern Aligned Rectilinear">

5. **Keep "goes straight on"** on the plan card, and the filament's **Z hop type** off "Slope" (above).
   Otherwise the head passes over the print before it reaches the block.

The trips between the two parts can leave fine strings, more so with damp filament.

### The printer's own timelapse, parked too (Snapmaker U1)

With **layer-intervalometer-park 0.3.2** and **Layer Intervalometer 0.3.2** or newer, the park
macro also takes the frames of the U1's built-in timelapse. While parking is on and the print has
the built-in timelapse on, the head can park for its frame at **every layer**, so the built-in
video shows the head at the same spot in every frame. Your camera still fires only on its own
layers.

**The printer's video always comes first:** with parking off, the plugin stopped or not installed,
the macro takes the built-in frame where the head is, exactly as the stock profile does.

#### Which frames are parked

Your choice, on the plan card under the parking rows: "For the printer's own timelapse, park"
(since plugin 0.6.3).

| Choice | The built-in video | The print |
| --- | --- | --- |
| for every frame, all at the same spot (the default) | the head at the spot in every frame | about 4.5 s longer a layer |
| only on the layers parked for a picture | the head at the spot on your camera's layers, where it is on the others | only your camera's parks |
| never: its frames are taken where the head is | as with the stock profile | only your camera's parks |

"Never" needs layer-intervalometer-park **0.3.4**; with an older one the frames on your camera's
layers are still parked, and the plan card says to update.

While the built-in timelapse records, the print card says so and how its frames are parked. On a
U1 it also links to Fluidd's Timelapse page, where the printer keeps its own videos.

#### What parking every frame costs

About 4.5 s a layer:

| Part of a park | About |
| --- | --- |
| Lift and move to the spot | 0.8 s |
| Wait at the spot before the frame | 1.5 s (a setting, below) |
| Wait for the frame to be taken | 0.5 s (on your camera's layers, the page's wait instead) |
| Move back and lower | 0.8 s |

So a 15-layer test cube takes about a minute longer, a 300-layer print about 23 minutes, and a
450-layer print about 34. The plan card shows the cost during the print.

**The wait before the frame is a setting** (since plugin 0.5.0): on the plan card, "For the
printer's own timelapse, wait ... seconds at the park before its frame". It shows only on a
printer with its own timelapse, and a change counts from the next print. 1.5 s is the shortest,
because during a print the U1's camera shows the head as it was up to about a second earlier: a
frame asked for as soon as the head arrives still shows it moving. Make it longer if a frame
still does.

#### Turn it on

1. Install both packages, 0.3.2 or newer, from the store (the park package restarts Klipper once,
   so not during a print).
2. In the printer profile you use with the built-in timelapse, in the slicer:
   - **take this line out of "Before layer change G-code"**; the park macro takes that frame now:

     ```
     TIMELAPSE_TAKE_FRAME
     ```

   - keep `LI_PARK_SHOT LAYER={layer_num}` in **Timelapse G-code**, and
     `LI_PARK_SHOT LAYER={total_layer_count}` at the top of **Machine end G-code** (section 9 above);
   - slice again: a file sliced before the change still has the stock line and no park line.
3. On the plugin's page, switch on **Take pictures** and **Move the head out of the way for each
   picture**.
4. Start the print with the printer's own timelapse on, as you always would (the option when you
   start the print on the U1). The plan card then says how its frames are parked.

#### Turn it off for one print

Nothing to reslice; the same file works either way.

- **Parking off on the page** (or Take pictures off): the built-in frames are taken where the head
  is, as with the stock profile, and nothing is added to the print time. Works mid-print too, from
  the next layer.
- **The printer's own timelapse off** for that print: no built-in frames and no parks for them.
  Your camera's parked pictures go on as set on the page.
- **"Only on the layers parked for a picture" or "never"** on the plan card: only your camera's
  layers park. A change counts from the next reading, mid-print too.

#### Turn it off for good, or remove the park package

Do it in this order:

1. In the slicer, **put `TIMELAPSE_TAKE_FRAME` back** in "Before layer change G-code", and take
   the two `LI_PARK_SHOT` lines out of "Timelapse G-code" and "Machine end G-code".
2. Slice your files again.
3. Then uninstall **layer-intervalometer-park**.

Why the order matters: once the stock line is out, the park macro is what takes the built-in
frames, so without the macro and without the stock line the built-in video gets no frames. And a
file sliced with `LI_PARK_SHOT` needs the macro: without it Klipper does not know the command, and
a print that reaches it can stop.

#### Good to know

- **Kept, the stock line costs no frame**, but on parked layers its frame comes first, so that
  frame is not parked. If the built-in video still jumps, look there first.
- **The End G-code line** (`LI_PARK_SHOT LAYER={total_layer_count}`) adds one more built-in frame:
  the finished print, parked.
- **With no box and no camera on USB**, switch **Take pictures** and parking on all the same: the
  built-in frames are parked, and the recent prints card counts each picture for your camera as
  missed (no box). That is expected.
- **Only on a U1.** On any other printer the macro never sends `TIMELAPSE_TAKE_FRAME`.

## 10. Make the video

The pictures are on the camera's card (or the phone). Copy them to a computer, in one folder. A
webcam's pictures are on the printer: under Recent prints, Webcam pictures, press **Make the
video** beside the print's folder (plugin 0.7.3 and later). The video tool opens in a new tab with
the pictures already in it, handed over from the printer's page inside your browser; go on from
step 2 of the tool. If the browser blocks the new tab, allow pop-ups for the printer's page. Or
download the folder as a zip and unzip it (section 7.6).

### 10.1 With the video tool

**[The video tool](https://mauker.com.br/tools/timelapse-video-maker/)** is a web page that makes the video on your own computer: nothing is uploaded, the pictures never leave it.

1. Drop the folder of pictures on the page, or choose them. It puts them in the order they were
   taken and sets aside anything it cannot open, saying which.

   **Raw files from Nikon (NEF), Canon (CR2, CR3), Olympus and OM System (ORF) and Sony (ARW)
   are read:** the page uses the JPEG the camera keeps inside each one, the picture as the camera
   made it. Most keep it at full size: Nikons, Canons from the 7D Mark II on and every CR3, and the
   newer Sonys (A7 IV, A1). Some keep a smaller one: an older Canon CR2 at half size (1936 x 1288
   from a 1000D), an older Sony at 1616 x 1080 (A6300, A7 III, RX100), an Olympus at 1600 x 1200
   (E-series) or 3200 x 2400 (OM-D, OM System). The video is never larger than the pictures. An
   ORF or CR3 laid out in a way the page has not seen yet is set aside when you choose it, saying
   so, as is the extra ORI file of an Olympus high-resolution shot. With raw and JPEG together, each shot is used once,
   from its JPEG. To develop the raw files yourself, export JPEGs with darktable, RawTherapee or
   the camera maker's own software and use those.

   **Other raw files (DNG and the like) are set aside:** shoot JPEG (or raw and JPEG together),
   or convert them to JPEG first with the same software.
2. Choose the frames a second, 1080p or 4K, and how long the last picture (the finished print)
   stays on screen. The page says how long the video will be before it makes it.
3. **Make the video**, watch it on the page, and **Download** the MP4.

![The video tool after making a video: the pictures chosen, the settings, and the video ready to play and download](images/video-tool.png)

It needs a browser that can encode video: Chrome, Edge or Safari on a computer (tested on a Mac).
Browsers allow that only on an `https` page or on the computer's own, which is why the tool lives on its own site and not on the printer's page. The plugin's page links to it: **Make the video**,
in the Recent prints card.

To run it without the internet, from the top folder of a copy of this repository:

```sh
python3 -m http.server 8000 -d video-tool
```

then open <http://localhost:8000>.

### 10.2 With ffmpeg

[ffmpeg](https://ffmpeg.org) does it in one line. From the folder with the pictures, for 30 frames a
second, 1080p, high quality:

```sh
ffmpeg -framerate 30 -pattern_type glob -i '*.JPG' -vf "scale=1920:-2,format=yuv420p" -c:v libx264 -crf 18 timelapse.mp4
```

- Change `*.JPG` to match your camera's file names (`*.jpg`, `DSC_*.JPG`, and so on).
- At 30 frames a second, 450 pictures make 15 seconds; at 24, about 19.
- If the light changed during the print, add ffmpeg's `deflicker` filter:
  `-vf "deflicker,scale=1920:-2,format=yuv420p"`.
- On Windows, `-pattern_type glob` is not available: rename the pictures to a numbered sequence and use `-i IMG_%04d.JPG` instead.

## 11. Troubleshooting

<table>
  <tr><th align="center">Issue</th><th align="center">Steps</th></tr>
  <tr>
    <td align="center" valign="middle">The box is not found</td>
    <td valign="middle"><ul>
      <li>Use a data USB cable, not a charge-only one.</li>
      <li>Look at <strong>Help and diagnostics</strong> on the page: every serial device the printer has is listed by name. A box shows as a MicroPython board.</li>
      <li>Unplug the box and plug it back in. If the page says the box is at its prompt, its program stopped: plug it in again, and if it keeps happening, copy the firmware again (section 4).</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">Shots are sent but there are no pictures</td>
    <td valign="middle"><ul>
      <li>The camera is asleep, in a menu, or in a remote mode that blocks the cable.</li>
      <li>Autofocus could not find focus: switch the lens to Manual Focus (M or MF).</li>
      <li>The cable is in the wrong socket, or not fully inserted.</li>
      <li>For the phone, its camera app is closed or in the background.</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">Bluetooth</td>
    <td valign="middle"><ul>
      <li>The box card says what the radio is doing. "Starting" for the first few seconds after the box is plugged in is normal.</li>
      <li>"Did not start": unplug the box and plug it in again, on another USB port if it keeps happening. The other outputs still fire meanwhile.</li>
      <li>A phone that will not reconnect: <strong>Forget paired phones</strong> on the page, remove the box on the phone, and pair again.</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">Pictures by layer never come</td>
    <td valign="middle"><ul>
      <li>The slicer does not write layer numbers: the page says so after ten minutes of a print. Use pictures by time, or a slicer that writes them.</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">Parked pictures are taken without parking</td>
    <td valign="middle"><ul>
      <li>The plan card says why. Most often the slicer line is missing from Timelapse G-code, or the print was sliced before you added it: slice again.</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">The U1's own timelapse still jumps</td>
    <td valign="middle"><ul>
      <li>The stock <code>TIMELAPSE_TAKE_FRAME</code> is still in the slicer's Before layer change G-code: its frame comes first and is not parked. Take it out and slice again (section 9).</li>
      <li>The park macro is older than 0.3.2: the plan card says to update it.</li>
      <li>Parking or Take pictures is off: the frames are then taken where the head is, as before.</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">The webcam misses its pictures</td>
    <td valign="middle"><ul>
      <li>No webcam found: check its cable; the box card's Webcam row shows it within a few seconds.</li>
      <li>Another program streams the webcam: the Webcam row names it. Choose its snapshot under "Webcam pictures from" (section 7.6).</li>
      <li>The printer's disk is nearly full: download the folders you want, then delete them under Recent prints.</li>
      <li>Nothing happens at all: Webcam is not ticked under "What fires on each shot".</li>
    </ul></td>
  </tr>
  <tr>
    <td align="center" valign="middle">Missed shots</td>
    <td valign="middle"><ul>
      <li>The recent prints card gives each miss its reason: no box, the box did not answer, no phone connected, a layer that came and went between two looks (a gap setting longer than a layer takes), or, with parking, the head parked and came back between two looks (the printer was too busy to be asked in time).</li>
    </ul></td>
  </tr>
</table>

## 12. Tested hardware

Every camera, phone, printer, slicer and box tried so far, and how each one fired, is in
**[TESTED_HARDWARE.md](TESTED_HARDWARE.md)**: cameras with a column for each way of firing, then
phones, printers, slicers and boxes.

Tried a camera or a printer not listed there? Results, good or bad, are always welcome as an issue
on the project's GitHub page, or as a pull request that adds a row.

## 13. Support the project

Layer Intervalometer is free software, made in spare time. If it is useful to you, a coffee
helps keep it going:

[![Support Layer Intervalometer on Ko-fi](video-tool/kofi-button.svg)](https://ko-fi.com/A623L7G)

Telling others about it, and reporting what worked on your camera and printer, helps just as much.
