<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Layer Intervalometer

An intervalometer is the remote that makes a camera take a picture every so often. This one's
interval is a layer: the printer presses your own camera's shutter once per layer, so the
timelapse of a print comes from a real camera rather than the built-in one.

**The video is made on your computer.** The pictures stay on your camera's card; open the
[video tool](https://mauker.com.br/tools/timelapse-video-maker/), drop the folder of pictures on
it, and download the MP4. It runs in your browser, with nothing uploaded, and reads JPEG and the
raw files of Canon, Nikon, Sony, Olympus and OM System. The page's Recent prints card links to
it too.

## What this version does

**With Take pictures switched on, it takes a picture at each new layer of every print while the
box is plugged in, every few layers, or every few seconds, as you choose, and one more when the
print is over.** A free-running timer also takes pictures every few seconds, printing or not,
from the moment you start it. The box is a small board on a USB cable that fires your camera;
version 0.0.13 finds it on the printer's USB ports, follows each print, and asks the box to fire,
layer 0 (the empty bed) included. **It starts switched off**: nothing is fired during a print
until you switch it on.

- Open **Layer intervalometer** in the Bespok3d app, or `/layer-intervalometer/` on the printer's
  own web address, to see the page. On a computer it is a set of cards; on a phone one column with
  a large Test shot button, and the timer, the recent prints, the box and the help folded below.
  It shows the box (its board, firmware, the ways it fires, and with box firmware 0.4.0 what its
  Bluetooth is doing and the name a phone lists it under), a "Next step" card while there
  is something left to set up or to look at, guides for each way of firing and for first setup (since 0.6.2 with drawings),
  and in its help every serial device on the printer by name.
- **Take pictures**, the switch at the top: off until you switch it on, and saved the moment you
  flip it.
- **The plan and the timer's settings**, each saved on the printer by its own Save button and
  applied at once; the plan says what it will do in a sentence:
  - **During a print, a picture every few layers or every few seconds.**
  - **A picture every N layers**: 1 is every layer. With more, a picture is taken whenever a new
    block of N layers begins, so a layer too short to be seen does not cost its block's picture.
  - **A picture every so many seconds** (10 unless you change it, 1 to 3600): the clock starts at
    layer 1 and stops while the print is paused. If the printer never says which layer it is on,
    it starts with the print.
  - Either way, the empty bed is taken: every N layers takes layer 0, and by time the first
    picture comes as the print starts, so a printer that never says its layer gets it too. The
    page shows roughly how many pictures an hour an interval makes.
  - **Never two pictures closer than** a number of seconds (2 unless you change it, 0 to 60): for a
    camera that needs time to write. A picture due sooner waits until the gap has passed, then
    fires. While it waits, no layer is read, so a gap longer than a layer takes loses pictures,
    and the record says so.
  - **One more picture when the print is over**, however it ended: on unless you switch it off.
  - **The free-running timer's** interval (10 seconds unless you change it), the hours after which
    it stops by itself (8 unless you change it; 0 for never), and what it does when a print starts
    while it runs: keep going beside the print's pictures (the default) or pause until the print is
    over. It notices a print within a few seconds of its start.
- **Start the timer** and **Stop the timer**, on the page: the first picture is taken at the
  start, then one every interval. It does not wait for Take pictures, which is about prints, and a
  restart of the printer ends it. The page shows when it started, when it will stop by itself, and
  its pictures asked for, sent and missed.
- The page also shows the print: the file and the layer out of how many. For the last few prints
  it counts the shots asked for, the ones the box sent, and the ones missed, with why (no box,
  the box did not answer, no phone connected, or a layer that came and went between two looks),
  the pictures that were due while Take pictures was off, and how the print ended. When a print
  goes straight back to idle, the printer's own job history is asked how it ended, so a cancel is
  called a cancel on printers that do not hold that state. That record is kept on the printer
  and survives a restart.
- Layer pictures need the slicer to send `SET_PRINT_STATS_INFO`, which is how the printer learns
  which layer it is on. If it never says, the page tells you, rather than taking nothing in
  silence.
- **Test shot** is live while a box is found, whether Take pictures is on or not, and keeps
  the minimum gap. The page then says what the box answered for each output: for Bluetooth,
  "sent" when the phone was sent the key, or why not (no phone connected, or a link that is not
  encrypted yet). Nothing comes back from the phone or the camera, so "sent" is as far as the page
  can see: look at the camera. Since 0.6.1 a test shot first clears the print card of a finished
  print, so its picture is not taken for the test shot's; the card's own **Clear** button does
  the same, and Recent prints keeps the print.
- **A webcam** (since 0.7.0): plug a USB webcam into the printer and tick **Webcam** under "What
  fires on each shot". No box and nothing else to install: the plugin reads it, or, when another
  program streams it (Camera HW Accel on a U1, crowsnest elsewhere), takes that program's
  snapshot; a camera on the network can be chosen by its snapshot address. Its pictures are kept
  on the printer, a folder per print; the Recent prints card lists them to make the video from
  (since 0.7.3: the video tool opens in a new tab and is handed the folder, nothing uploaded), to
  view on the page (0.7.3), to download as a zip, or to delete, with what they take and the disk
  left above them and Clear all below (0.7.3); the print card shows the latest. The page's Webcam guide (since 0.7.1) has the
  steps.
- **A faults line can be cleared** (since 0.7.0): the line under the box or the USB camera
  companion saying it got past a fault has a **Clear**; it comes back with the next fault, and the
  Faults card keeps every one.
- **What fires** (since 0.0.20, with box firmware 0.5.0 or later): in the box card, switch each
  kind of output on or off (phone over Bluetooth, shutter cable, infrared light), and tick the
  infrared codes to send, Nikon's, Canon's, Pentax's and Sony's, in the order you want: drag a row,
  or type its place. Save the outputs, and every shot carries that choice, the test shot included.
  Since 0.0.26, with box firmware 0.6.0 on our carrier board, a servo that presses the camera's
  own shutter button is a choice too, off until you tick "Servo": the box cannot tell whether one
  is plugged in. The box's own button still fires everything it has, as a test of the board. A box on older
  firmware fires everything whatever is chosen, and the card says so. Canon's code is not yet tried
  on a camera, nor are Pentax's and Sony's, and many Canon bodies have no infrared receiver.
- **Faults** (since 0.0.27, with box firmware 0.6.1 or later): the box keeps firing through a
  fault rather than stopping, and the box card says how many it got past since it started and
  what the last one was, or that there were none. Since 0.6.0 the USB camera companion's faults
  are there too, with companion 0.4.0 or later, on its own row. The "Faults" card lists every
  fault the printer has seen, newest first (the last 20), each marked Box or USB camera and with
  its traceback when there is one, kept on the printer in `box-faults.json` beside the settings,
  so they stay after either is unplugged; "Ask now" asks both at once.
  `/layer-intervalometer/box/faults` is that list as JSON, behind the same login. A box on older
  firmware, or an older companion, shows nothing about faults.
- `/layer-intervalometer/health` answers with the service's name and version. It asks the printer
  nothing, so it is the thing to look at when something else is wrong.
- `/layer-intervalometer/status` is what the page reads, `/layer-intervalometer/settings` is where
  it reads and saves the settings, `/layer-intervalometer/test-shot` is what the button posts to,
  and `/layer-intervalometer/timer/start` and `/layer-intervalometer/timer/stop` start and stop the
  timer. All of them need the same login as the rest of the printer's web interface: the device
  names carry serial numbers, and the rest decide when your camera fires. Everything that changes
  something also takes only a request sent as JSON, which a page on another site cannot send.

**A video of a chosen length** (since 0.0.15): instead of every N layers or every few seconds,
choose how many seconds of video you want and at how many frames a second. Each print's own
number of layers decides how many layers apart the pictures go (on a 600-layer print, 10 s at 30
frames a second is a picture every second layer, 302 pictures), and the plan card shows it for
the print running. Pictures are only taken at layer changes, so a print with few layers gives a
shorter video, and the card says so.

**Parked pictures** (since 0.0.14): with "Move the head out of the way for each picture" on, the
head is lifted a little, moved out of the camera's way and held there for the picture, then goes
straight on to where the next layer starts (since 0.9.1, with layer-intervalometer-park 0.4.0) or
back to the print first, as the plan card chooses, for each layer or time picture during a print,
and since 0.0.17 for the finished print too. The empty bed is taken where the head is. It takes two things besides this plugin, once:

- the companion package **layer-intervalometer-park**, which places the Klipper macro
  `LI_PARK_SHOT` (installing it restarts Klipper once; it lives apart so that this plugin's
  updates never do);
- the line `LI_PARK_SHOT LAYER={layer_num}` in the slicer's printer settings, "Timelapse G-code"
  (Snapmaker Orca and Orca Slicer have it). Everything else is set on this page, so changing how
  often or where the head parks never needs a reslice;
- the slicer's print sequence set to "by layer" (the default). "By object" is not tested and
  not supported for now: it prints each part to the top before the next, so layer numbers
  repeat per part and pictures and parks would follow the wrong layers;
- for the finished print to be parked too, the line `LI_PARK_SHOT LAYER={total_layer_count}` at
  the very top of the slicer's End G-code. Without it the last picture is taken when the printer
  says the print is over, after its end G-code has run (on a U1 the bed has dropped by then).

The spot is the back of the bed unless you type X and Y (on a Snapmaker U1, X 135.5 and Y 267,
well short of the tool docks); the lift is 2 mm and the wait 1.5 s unless you change them. A
picture that cannot be parked (no macro, the slicer line missing, a spot the printer cannot
reach, a Klipper restart) is taken where the head is, and the plan card says why.

**Straight on or back to the print** (since 0.9.1): before, the head always went back to
where it left the print, and only then did the slicer move it on, so on a print with a prime
tower behind the part it crossed the part on its way to the tower, and ooze could land there.
Straight on, the default, the macro leaves the head at the spot and the slicer's own next lines
take it to where the next layer starts; Snapmaker Orca writes a travel there before it prints
again. "Back to the print first" is for a slicer that does not. It needs layer-intervalometer-park
0.4.0 or newer (with an older one the head goes back, and the plan card says so), and a spot at
least 30 mm from the edge of what the head can reach: the slicer's lift after the park circles
around the spot, so a spot nearer the edge goes back to the print, and the card says why. The
30 mm covers a Z hop of up to about 5 mm with the spiral at 3 degrees; with a bigger hop or a
flatter "Traveling angle" in the slicer, choose "back to the print first". Set the spot before the
print: moved during one, the new spot may not be used until the next, and while the one still in
use is too near the edge the head goes back to the print.

Straight on also needs the filament's Z hop type not to be "Slope", which some stock profiles set
(Snapmaker's PLA SnapSpeed among them): the slicer's first move after the park then goes back over
the print. In the settings of every filament in the print, under "Setting Overrides", set "Z hop
type" to "Spiral", and slice again. For a print in one colour, which has no prime tower, a block printed
beside it can catch the ooze: the
[user guide's section 9](https://github.com/Mauker1/Layer_Intervalometer/blob/main/GUIDE.md#9-move-the-head-out-of-the-way-parked-pictures)
shows how.

**The printer's own timelapse, parked too** (since 0.3.2, with layer-intervalometer-park 0.3.2;
Snapmaker U1 only): while parked pictures are on and the print has the U1's built-in timelapse
switched on, the macro parks at every layer for the built-in camera's frame, not only on the layers
your camera takes, so the built-in video shows the head at the same spot in every frame. Your
camera still fires only on its own layers. Take the stock `TIMELAPSE_TAKE_FRAME` out of the
slicer's "Before layer change G-code": the macro takes that frame now, in place when parking is
off or this plugin is stopped or absent, exactly as the stock line did. Each layer costs about 4.5 s
more while it records (300 layers, about 23 minutes); the plan card says so. On any other printer
nothing changes.

Since 0.6.3 the plan card lets you choose which of those frames are parked: every frame (the
default, as above), only the frames on the layers parked for a picture (the others are taken where
the head is, and cost no time), or none (every frame where the head is; needs
layer-intervalometer-park 0.3.4). While the built-in timelapse records, the print card says so and
how its frames are parked, and on a U1 it links to Fluidd's Timelapse page, where the built-in
videos are.

**A camera on the printer's USB, with no box** (since 0.0.19): install
the companion package **layer-intervalometer-usb** and plug the camera into the printer by its own
USB cable. The companion speaks to the camera through gphoto2 and answers this plugin as a box
does, with the output "usb", so everything on this page works the same. "Sent" for usb means the
camera took the trigger; the picture stays on the camera's card. Since 0.4.0 a box and the
camera on USB fire together on every shot, unless "Camera on USB" is switched off on the outputs
card. Cameras gphoto2 can release are listed on the gphoto project's site; tried so far on a
computer: Canon EOS 1000D, Nikon D3100 and D7000. Since 0.6.1, with companion 0.4.1, a camera
with no card is said so on the Camera on USB row, and its shots count as missed. On a stock Snapmaker U1, the Canon PowerShot
ELPH 170 IS saved photos over USB with CHDK. The [USB companion README](../../usb-camera/doc/README.md)
gives the tested firmware and card setup.

How it finds the box, and what it will never do:

- It looks at the printer's serial devices by name only, never by number: on a Snapmaker U1 the
  first numbered devices are the toolheads, and opening one would take Klipper down.
- A device whose name says Klipper is never opened. A device is opened only if its name starts
  like a box's, and then the only thing sent to it is `hello`, until it has answered as a box.
  A found box is also sent `fire` when the settings call for a picture during a print, when the
  timer you started is due, and when you press the test shot button, and at no other time.
- A box that stops answering, a test shot included, is closed and shown as not answering, and
  looked for again a few seconds later. The printer is never kept waiting on it.
- After the serial devices, it tries the USB camera companion's socket,
  `/tmp/layer-intervalometer-usb.sock`, when that file is there. It is a local socket, not a
  device: the companion is what opens the camera.

## For other interfaces

Since 0.10.0, Fluidd, Mainsail and anything else connected to Moonraker can use the intervalometer
over the connection and the login they already have. Moonraker lists the component
`layer_intervalometer`, and it answers:

| Path | Method | What it does |
| --- | --- | --- |
| `/server/layer_intervalometer/status` | GET | Whether the plugin's service is running, and its version. Never an error |
| `/server/layer_intervalometer/summary` | GET | The camera, the plan, the newest print's shots, the timer and the latest picture |
| `/server/layer_intervalometer/test_shot` | POST | Takes one picture now. A picture not taken is an answer with its reason, in `outcome` |
| `/server/layer_intervalometer/take_pictures` | POST | `enabled`: switches the pictures of prints on or off |
| `/server/layer_intervalometer/start_timer`, `stop_timer` | POST | The free-running timer |

Over the websocket they are `server.layer_intervalometer.status` and so on. Moonraker sends
`notify_layer_intervalometer_changed` when the summary has changed, so there is no need to ask over
and over. The rest of the settings, and everything about a camera's address or key, stays on the
plugin's own page.

## What it does to the printer

Almost nothing. It places no Klipper configuration and patches no file. Since 0.10.0 it adds a small
component to Moonraker, with its own section of configuration, which only passes requests on to this
plugin (see "For other interfaces"). It sends no
G-code, with one exception since 0.0.14: when parked pictures are on, it sets the values of its
own park macro (`SET_GCODE_VARIABLE` for `LI_PARK_SHOT`, through Moonraker), and nothing else; the
macro itself comes in the companion package. It keeps two small files of its own, the settings and the shot record, in the plugin's data
directory under `var/lib/layer-intervalometer`. It asks Moonraker, over the printer's own loopback interface, how the print is going, and
asks it to do nothing but that one kind of line. It opens the box's USB serial port, and no other. Since 0.7.0, once **Webcam** is ticked, it also
reads a webcam: a USB video device whose driver is `uvcvideo`, never the printer's own cameras,
for one picture at a time in a process of its own, and never one another program is streaming
(it asks that program for its snapshot instead). The webcam's pictures are kept in
`var/lib/layer-intervalometer/webcam`, a folder per print, and never below 200 MB of free disk;
delete them from the page. Installing it restarts the web server so
the new page is served, and since 0.10.0 Moonraker too, so install it between prints; it does not
restart Klipper. Uninstalling it removes the service, the page and the Moonraker component, and
leaves the printer as it was.

## What is coming

The plan is in `DESIGN.md` at the root of the plugin's repository. Next: a box that fires the
camera by shutter cable, then by other means. Bluetooth to a phone works today.

## Use at your own risk

To the extent the law allows, this plugin is provided as is, without warranty; see sections 15 and
16 of the [licence](https://github.com/Mauker1/Layer_Intervalometer/blob/main/LICENSE).
