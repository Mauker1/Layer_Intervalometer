<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog

## 0.10.0

**The intervalometer is available through Moonraker.** Fluidd, Mainsail and anything else connected
to Moonraker can now see how the pictures of a print are going, take a test shot, switch the
pictures on and off, and start and stop the timer, over the connection and the login they already
have, and are told when something changes. Nothing new appears on screen from this alone: it is what
a card inside Fluidd needs, and that card comes separately.

**Your cameras' addresses and keys stay where they are.** They are not given out this way, and
neither are the printer's serial devices. Those settings stay on the plugin's own page.

**Installing now restarts Moonraker** as well as the web server, so install it between prints. An
update to this version asks you to agree to two new permissions for the same reason.

## 0.9.1

**After a parked picture the head goes straight on**, from the park spot to where the next layer
starts, instead of back to the print first. On a print with a prime tower between the part and the
spot it goes straight to the tower, so an ooze drop from the wait lands there and not on the part.
It is the default, needs layer-intervalometer-park 0.4.0, and "back to the print first" stays as a
choice on the plan card. 0.9.0, which brought it, was never released on its own: its entry below
has the details.

**Check the filament's Z hop type.** The head goes straight to the tower only if the filament's Z
hop type is not "Slope", which some stock profiles set (Snapmaker's PLA SnapSpeed among them): the
guide's section 9 says how to change it. Left on "Slope", the print and its pictures are fine, but
the head passes over the print on its way, as it did before.

**Moving the park spot during a print is safe.** A spot very close to the edge of what the head can
reach goes back to the print after each picture, because the slicer's lift circles around it. Moved
inward during a print, the plan card's new spot has room for that lift, but the macro can keep
parking at the old one for the rest of the print. The plugin now looks at the spot in use as well,
and goes back to the print while that one is too close to the edge. Without this the lift could
pass the edge, and the printer would stop the print.

**The guide has a tip for prints in one colour:** a sacrificial part beside the print, to catch the
ooze a prime tower would.

## 0.9.0

**After a parked picture the head goes straight on.** It used to go back to where it left the
print, and only then did the slicer take it on. On a print with a prime tower behind the part,
placed there to catch the ooze, the head crossed the part on its way to the tower, and a drop
landed on the part (a tester's video). Now the head goes from the spot straight to where the next
layer starts, the tower on such a print. It needs layer-intervalometer-park 0.4.0; with an older
one the head goes back as before and the plan card asks for the update.

The plan card has the choice, under the lift and the wait: straight on (the default) or back to
the print first, for a slicer that prints again right after its Timelapse G-code without a
travel first (Snapmaker Orca travels first). A spot closer than 30 mm to the edge of what the
head can reach goes back to the print all the same, since the slicer's lift circles around the
spot, and the card says why. The 30 mm covers a Z hop of up to about 5 mm with the spiral at its
usual 3 degree angle: with a bigger hop or a flatter angle, choose back to the print. It changes
nothing without parked pictures.

## 0.8.1

**A box unplugged and plugged back no longer stops the pictures.** Unplugging the box and
plugging it back while the service ran (for example, moving its XIAO onto a new board) left the
service holding a dead connection under the same port name. The next use of it failed in a way
the service did not catch: the page's test shot and "Ask the box now" were answered 502, and
worse, the threads that watch the box and follow the print stopped, so a print running then took
no more pictures until the service was restarted. Now a box that fails like this is a shot it did
not answer: the box is dropped and found again a few seconds later, and the print goes on taking
its pictures.

## 0.8.0

**A UniFi Protect camera can take the pictures.** "Webcam pictures from", under the outputs, has
a new choice: a UniFi Protect camera. Give the console's address, set its API key (made in
Protect's settings, under Integrations), and pick the camera from the console's own list. Each
shot asks the console once for the camera's picture, in the best quality it gives. A G4 Bullet
gives its whole picture; for some cameras the console refuses a full HD snapshot (a G3 Instant,
third-party cameras adopted into Protect) and gives its normal one instead, and the Webcam row
says so, with the size of the last picture. A camera the console has no picture of is a missed
shot that says so. Measured on two cameras, a picture from the console is at most
about 0.7 s old, so parked pictures stay parked. The key is kept on the printer in a file of its
own: the page only ever shows whether one is set, with Replace and Clear, and it is never in the
settings, the status or the log. Consoles come with a certificate of their own, accepted while
"The console uses its own certificate" is ticked (it is by default).

**A camera in Home Assistant can take the pictures.** "Webcam pictures from" also offers a camera
in Home Assistant, laid out as Protect's: Home Assistant's address as you open it in a browser
(no port is assumed: newer Home Assistant OS installs answer on port 80, older ones on 8123), a
long-lived access token made on your Home Assistant profile, and the camera picked from Home
Assistant's own list. Any camera Home Assistant shows works, Home Assistant doing the video
decoding rather than the printer. The token is kept as Protect's key is, in a file of its own:
never shown, with Replace and Clear. Measured on two cameras: a UniFi camera through Home
Assistant is as fresh and as quick as through Protect; a camera Home Assistant reads only from a
video stream (a Tapo C100, through Generic Camera) gives a picture of the moment, but after about
2.5 s. An address that does not answer says so by name (Home Assistant's, or the console's), and
an https address on a Home Assistant that answers plain http says to start it with http://.

**The Webcam row says when a picture is slower than the park's wait.** With parked pictures on,
a picture that took longer to come back than the head waits at the park may show the head
leaving. The Webcam row now says how long the last picture took and which wait to set. This
holds for every source: a stream camera through Home Assistant needs 3 to 3.5 s.

**Delete and Clear all ask once more for a few seconds only.** The first press still turns the
button into "Delete ... for good", but left unpressed it goes back to its first words after a few
seconds. Before, it stayed that way until a second press or a reload, so a stray press much later
deleted a folder, or every folder, for good. Asking to delete one folder also forgets an earlier
ask for another folder or for Clear all.

## 0.7.3

**Make the video, straight from the printer's page.** Each folder of webcam pictures on the Recent
prints card has a **Make the video** button. It opens the video tool on mauker.com.br in a new tab
and hands it the folder from this tab to that one, so there is no zip to download and unpack
first. Nothing is uploaded: the pictures come from the printer to your browser, as a Download
does, and go from one tab to the other inside it. The page sends them only to the tool it opened,
and the tool takes them only from the page that opened it. A line under the folders says how far
it got, or why it stopped (a pop-up blocked, the tool not answering because the computer is
offline, its tab closed on the way). It needs the video tool 1.1.0, published with this version.
Download still gives the zip.

**See a folder's pictures on the page.** Each folder also has a **View**, which opens its pictures
across the page as small tiles in the order taken, each opening whole in a new tab. Tiles load as
you scroll to them, so a folder of a few hundred pictures costs only what you look at, and the
printer makes no copies of its own to show them.

**What the webcam's pictures take, and Clear all.** Above the folders, a line says how many
folders and pictures are kept, their size, and the disk left on the printer. **Clear all** deletes
every folder at once; like Delete, it asks once more first and is not offered during a print.

**A stream address is refused with a hint.** An `rtsp://` address saved as the webcam's snapshot
address now says it is a video stream, not a picture, and what to give instead (the camera's
snapshot address, or one a bridge such as go2rtc gives), rather than only what an address must
start with.

**A little faster with a webcam that another program streams.** Once the program streaming the
webcam is found (Camera HW Accel, crowsnest), the next shots ask its snapshot at once for as long
as it keeps streaming, instead of first opening the webcam only to be told it is busy.

## 0.7.2

**Parked pictures from a webcam are parked.** On a Snapmaker U1 with Camera HW Accel, every
picture from the webcam showed the head over the print, although the head was waiting at the park
spot when the picture was asked for. HW Accel's snapshot answered the first request after a quiet
spell with a picture about two seconds old, and a request right after it with the picture of that
moment. A snapshot is now asked for twice and the second one kept, so the picture is the park's.
This holds for every snapshot the webcam takes: the program that streams it, or an address chosen
on the page. It costs about 20 ms a picture.

## 0.7.1

**The webcam has its guide**, as every other way of firing does: what you need, how to set it up,
how to check it, what each of its misses means, and a drawing of the webcam on the printer's USB
beside a camera on the network. The box card's list of ways of firing links to it as "Webcam".

**The webcam's picture shows with the USB camera companion installed.** With the companion
installed but no camera on USB open, the print card showed no picture after the webcam's shot. It
now shows the webcam's latest picture unless a camera on USB is open, and the box card says the
webcam takes the pictures.

## 0.7.0

**A webcam takes the pictures.** Plug a USB webcam into the printer and tick **Webcam** under
"What fires on each shot": it takes a picture at every shot, beside a box and a camera on USB, or
on its own with neither. A webcam has no card, so its pictures are kept on the printer, a folder
per print, and the Recent prints card lists them with their size, a **Download** as a zip, and
**Delete**. The print card shows the latest one. It takes no pictures until ticked, because they
fill the printer's disk (about 140 MB for a 450-layer print at 1080p), and it stops keeping them
when the disk is nearly full.

**A webcam that is already streaming is used as it is.** On a U1 with Camera HW Accel, or on a
printer with crowsnest, the webcam is held by the program that streams it. Layer Intervalometer
never takes it away: it asks that program for its snapshot instead, the same picture at no cost.
For any other program, or a camera on your network, choose its snapshot address from the
printer's own list of webcams, or type one, under the outputs.

**Light on the printer.** A free webcam is read directly, with nothing installed: about 9 MB for
the moment it takes the picture, in a process of its own that ends after each one, so a printer
with 256 MB is fine.

**The faults line under a device can be cleared.** A fault the box or the USB camera companion got
past stayed under its name for good. Clear hides it until a new fault comes; the Faults card still
lists every one.

## 0.6.4

**A camera on CHDK says its pictures are on its card**, instead of showing a small picture that
never changes. Through CHDK, the camera library on the printer can read only the first picture
after the camera is opened, so the page kept the print's first shot while the camera took twenty
more, and "Show the whole picture" failed with `gphoto2-108`. With layer-intervalometer-usb 0.4.2
the picture row now says the camera runs CHDK and that every picture is on its card as usual, and
the button and the stale-picture notice are not shown for it. Shots are counted as before.

## 0.6.3

**Choose which of the printer's own timelapse frames are parked** (Snapmaker U1). With parked
pictures on, the head used to park at every layer for the U1's built-in timelapse, whatever the
plan said, so a picture every 5 layers still parked every layer and looked like a bug. The plan
card now has a choice beside the wait for those frames: park for every frame (as before, and still
the default: the built-in video has the head at the same spot throughout), park only on the layers
parked for a picture (the other frames are taken where the head is, and the print is not slowed
for them), or never park for them (every built-in frame where the head is, as without this
plugin). "Never" needs layer-intervalometer-park 0.3.4; with an older one the frames on picture
layers are still parked, and the page says to update.

**The print card says when the printer's own timelapse is recording**, and how its frames are
being parked. On a printer that has one, the card also links to Fluidd's Timelapse page, where
its videos are, so you do not have to go looking for them.

**A small picture left from an earlier shot is said to be one.** When the camera on USB takes a
shot but does not send its small picture, the page kept showing the last one it had, with no word
that it was old (a tester's picture stayed at his print's first shot for 22 shots). It now says
which shot the picture is from and which shot the camera took last, and that the USB camera
companion's log says why.

## 0.6.2

**Drawings in the guides.** Seven of the page's guides now carry a small drawing, between what you
need and how to set it up: the shutter cable from the box's jack to the camera, the infrared light
aimed at the camera's receiver, a servo's arm resting by the shutter button and pressing it, the
box paired with a phone and pressing volume up, a camera on the printer's USB with a hub only if
the port is shared, a U1's bed from above with the park spot in front of the tool docks, and which
layers get a picture for each plan. They are drawn by the page itself in its own colours, light or
dark, and load nothing, so they work with no internet like the rest of the page.

**The Camera on USB guide points at the right card.** It still sent you to the "Latest picture"
card, which became a row of the print card in 0.6.0; it now says the print card's small picture.

## 0.6.1

**A Clear button on the print card.** Once a print is over, its counts, its per-output badges and
the small picture from a camera on USB stayed on the print card until the next print started, so
a test shot after it showed the old print's picture beside its own result. Clear empties the card
of all three; the print stays under Recent prints. A test shot now clears the card first, so the
picture that shows up is the test shot's. The time of the last clear is the printer's own, kept
with the settings, so every browser shows the same card.

**A camera on USB with no card is said so, and its shots count as missed.** A camera with its card
left out still takes the picture, keeps it in its own memory, and loses it; until now every such
shot counted as sent. With USB camera companion 0.4.1 the Camera on USB row says "no card: the
pictures are not kept", with a hint to put one in, and each shot after the first counts as missed,
"the camera on USB has no card". The first one counts as sent, because the camera says where it
saved a picture only after the shot is answered. With an older companion nothing changes.

**The video tool, at the top of this page.** How to turn the pictures into the video is now said
first, with a link to the video tool, rather than only on the plugin's own page.

## 0.6.0

**A tidier page.** The small picture from a camera on USB now sits in the print card, under the
shot counts, since the two go together; the "Latest picture" card is gone. "Show the whole
picture" opens the whole picture in a card across the page, under the print and box cards, and
its Close button puts it away when you are happy with the framing.

**The box card is a row per device.** The box, the camera on USB (while the USB camera companion
is installed) and the phone (while the box has Bluetooth) each get a row: the device's name on a
label whose dot shows its state, then the state in words, a hint when there is one, and its
faults. The board, firmware and port, which made the card's first lines long, are folded under
"Details".

**One Faults card for the box and the camera on USB.** With USB camera companion 0.4.0 the
companion tells the faults it got past too: its camera process ending on its own, as a crash of
the camera library does, and any error it caught and went on after. They are kept with the box's,
marked Box or USB camera, and "Ask now" asks both. Without the companion the card says what it
takes, and links to the Camera on USB guide. A fault is no longer kept twice when another came
in between.

**Parked prints no longer say their shots were due "while pictures were off".** With parked
pictures on, every shot after the first was also counted on the Recent prints line as due while
pictures were off (the cone of 2026-12-11: 134 shots sent, "133 due while pictures were off").
Only that line was wrong, since 0.1.0: every shot was taken and counted as sent.

**Plainer guides and help.** The guides no longer stop mid-sentence for which camera or servo a
step was measured on: the tested hardware list holds that, and each guide links to it. The help
card's long paragraph is a short list.

## 0.5.0

**The box card names the camera on USB.** With the USB camera companion 0.3.0, the card says which
camera is plugged in and switched on, or that none is found, instead of telling you to take a
test shot to see. A camera switched off, gone to sleep or unplugged shows as none within a few
seconds, before it costs a picture. An older companion is asked too, says nothing, and the card
reads as before.

**The latest picture from a camera on USB, on the page.** With the USB camera companion 0.3.0, a
new "Latest picture" card shows the camera's own small copy of every picture as soon as it is
taken, during a print too: enough to see that the head was out of the way. Between prints,
"Show the whole picture" reads the latest shot's whole JPEG off the card, for framing the bed
before you start. It is not offered during a print, since reading it holds the camera for a few
seconds. A camera saving RAW alone has no JPEG to show, and a box cannot send pictures back at
all, so the card shows only while the companion is found. The pictures are guarded like the rest
of the page.

**The wait before the printer's own timelapse frame is a setting.** On a Snapmaker U1 with parked
pictures on, the head waits at the spot before each frame of the printer's own timelapse, so the
frame shows it still. That wait was fixed at 1.5 s; it is now a field on the plan card, shown only
on a printer with its own timelapse, from 1.5 s, the shortest our printer tests proved, to 10 s.
A longer wait helps if a frame still shows the head moving. It needs no new park package.

## 0.4.2

**The print card shows each output's count.** The badges of 0.4.0, "infrared 7 of 7, USB camera
5 of 7", now sit under the shots counted at the top of the page too, for the print being
followed or the one that just ended, so you can see a camera falling behind without scrolling
down to Recent prints.

**The page's guides, reviewed and brought up to date.** Every way of firing (shutter cable,
infrared, servo, phone over Bluetooth, camera on USB) now has the same four parts, in the order you
do them: what you need, set it up, check it, and if it does not fire, each problem led by the
page's own words for it. Each ends with links to the full guide's section and to the hardware
tried so far, now in a document of its own, `TESTED_HARDWARE.md`, with a table of cameras and the
ways each fired, then phones, printers, slicers and boxes.

Two new sections: **Parked pictures** (the slicer lines, the same for Snapmaker Orca and mainline
OrcaSlicer, and what each parking message means) and **The U1's own timelapse** (turning it on and
off, and what it costs). First setup now covers a camera on USB and parking, Before each print
asks for the camera's auto power off at its longest, and When shots are missed explains the counts
per output of 0.4.0. Phone over Bluetooth says to untick it when no phone is used: since 0.4.0 an
unused phone counts as a miss of that output on every shot.

**The standalone install carries the USB camera companion,** so it has what the Bespok3d store
has. On a U1 the installer asks for it like the park macro (yes by default; `--usb`, `--no-usb`),
unpacks gphoto2 from the wheel in the tarball into an environment of its own (no pip, no
internet), and starts it at boot beside the plugin; the uninstaller removes it. Where it cannot
go, it is left out with the reason and the rest installs: a Python other than 3.11 on 64-bit ARM,
or, for now, a printer other than a U1, where the service would need a udev rule to open a USB
camera. Every package of the repo is now checked against the tarball by a test, so none can be
left out of the standalone install again without anyone noticing. Where Bespok3d has the park
macro installed, the standalone install now leaves its own out and uses Bespok3d's, and its
uninstall leaves Bespok3d's in place.

## 0.4.1

**The page says the USB camera companion is installed, not that a camera is found.** 0.4.0 said a
camera on USB was found beside the box even with none plugged in: the companion cannot tell
whether a camera is there until a shot. The box card and the outputs card now say the companion is
installed, and that a test shot shows whether a camera answers. A shot's answer reads "Fired."
rather than "The box answered.", now that a shot can go to a box and a camera on USB.

The camera on USB has its own section in the page's guides, linked from the box card like the
other ways of firing, and it names the companion package, so it reads right for the standalone
install as well as for the Bespok3d store.

## 0.4.0

**A box and a camera on USB fire together.** With the USB camera companion installed and a box
plugged in, every shot now fires both, at the same moment, so one print can make two timelapses:
say a DSLR on the box's cable and a compact on USB. Before, a box plugged in took the camera on
USB's place. Neither waits for the other, and unplugging either leaves the other firing. To fire
only the box, switch off the new **Camera on USB** under "What fires on each shot"; it is on by
default. The box card says when a camera on USB is found beside the box. With parked pictures,
set the page's wait for the slower of the two.

**Each output is counted on its own in the recent prints card**, "servo 15 of 15, USB camera 13
of 15", under each print's line. A shot still counts as sent when any output fired, but a shot
one output missed while another fired is now shown ("Missed by one output", with the reason), so
a second camera that keeps missing no longer hides behind the first. The guide's section 8 now
says what "sent" means for each kind of output: only a camera on USB through CHDK confirms a
saved picture.

## 0.3.4

**A camera on USB running CHDK counts its pictures as sent.** With layer-intervalometer-usb 0.2.1
(contributed by Cameron Condry), a Canon compact running CHDK fires over USB, and the companion
answers once the camera has saved the picture: 4.5 to 6 s on a tester's PowerShot ELPH 170 IS. The
plugin waited 5 s for any answer and the companion 1.5 s, so every saved picture was counted as
missed ("0 sent" on a print with 29 pictures on the card). The plugin now gives the companion 9 s;
a box is still given 5 s. While the plugin waits, it does not read the print, but such a camera
can take no other picture meanwhile, and the park macro keeps parking on its own.

- `gphoto2-6` now says the camera needs a box, or CHDK on a Canon compact. The same message from a
  camera that has CHDK means it was started without it: start it from its CHDK card.
- A slow shot says to check the camera's card before trying again: a picture saved after the
  wait still counts as missed, though it is on the card.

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
