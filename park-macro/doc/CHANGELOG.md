# Changelog: Layer Intervalometer, park the head

## 0.4.0

**The head can go straight on after a picture.** After each park the macro took the head back
to where it left the print, and only then did the slicer move it to where the next layer starts.
On a print with a prime tower behind it, placed to catch the ooze, the head crossed the print on
its way to the tower, and a drop landed on the print (a tester's video). With Layer
Intervalometer 0.9.1 or newer and its page set to "straight on" (its default), the macro puts the
G-code state back but leaves the head at the spot, and the slicer's own next lines take it
straight to the tower or wherever the layer starts (with the filament's Z hop type not on "Slope":
the guide's section 9). The lift is taken off at the spot first, so
the head is at the height the slicer expects whatever it moves next, and a print in relative
coordinates (G91) goes back as before. On its own, or with an older plugin, the macro still takes
the head back, as before. Installing it restarts Klipper once.

## 0.3.4

**The head stays put after the last picture.** The End G-code's call, `LI_PARK_SHOT
LAYER={total_layer_count}`, parked the head for the picture of the finished part and then took it
back to the print, where there is nothing left to print, before the End G-code moved it away
again. The macro now knows that call by its layer reaching the print's layer count, and after it
puts the G-code state back without moving the head (a tester's report). Every other park is as
before.

**The printer's own timelapse frames can all be kept where the head is** (Snapmaker U1). With
Layer Intervalometer 0.6.3 and its plan set to never park for the built-in timelapse, the macro
takes each built-in frame where the head is, before any park, even on a layer it parks for a
picture. With the plugin's other two choices, or an older plugin, nothing changes. Installing it
restarts Klipper once.

## 0.3.3

**Each call now notes its layer**, so that Layer Intervalometer 0.3.3 arms the park for the
next call rather than by the printer's layer number. Snapmaker Orca and mainline OrcaSlicer call
the macro at the same moment, between two layers, with numbers one apart, and the old way only
matched Snapmaker Orca's: with mainline OrcaSlicer the parks were given up. Now one slicer line,
`LI_PARK_SHOT LAYER={layer_num}`, works in both. The macro parks and moves exactly as before; it
only sets one more variable at the end of every call. Installing it restarts Klipper once.

## 0.3.2

**The U1's own timelapse frames are now taken with the head at the spot.** Neither 0.3.0 nor 0.3.1
was published: on the test prints their frames still showed the head where the layer ended or on
its way, because during a print the U1's camera gives a picture of the head as it was up to about
a second before it was asked. 0.3.1's 0.6 s wait did not help either: it only added time to the
moves, and the frame was still asked for at once. The macro now holds the head at the spot for
1.5 s, for real, before it asks for the built-in frame, only while the built-in timelapse records.
A built-in park takes about 4.5 s a layer now. On any other printer nothing changes.

The README now says what the built-in parks cost, how to skip them for one print, and what to put
back in the slicer before uninstalling this package.

## 0.3.1

**The U1's own timelapse frames are now taken with the head at rest.** 0.3.0 was never published:
on the first test print its frames still showed the head moving, because the U1's camera takes
each frame from its live video, which shows the head a little late (0.3 to 0.5 s, measured). The
macro now waits 0.6 s after the head has arrived before it asks for the built-in frame, only while
the built-in timelapse records. A built-in park takes about 3.5 s a layer now. On any other
printer nothing changes.

## 0.3.0

**On a Snapmaker U1, the printer's own timelapse is parked too.** The built-in camera's frames
showed the head anywhere on the bed, because the stock profile asks for them in "Before layer
change G-code" with nothing to wait for the head. The macro now takes those frames itself. While
the print has the built-in timelapse on and Layer Intervalometer's parked pictures are on (plugin
0.3.0), it parks at every layer and takes the frame once the head is at the spot, so the built-in
video holds the head still. A park for the built-in frame alone fires no picture of your camera
and waits half a second. With parking off, or the plugin stopped or absent, it takes the frame in
place, as the stock line does, so the built-in video never loses a frame to this package. Take
`TIMELAPSE_TAKE_FRAME` out of the slicer's Before layer change G-code; kept, it costs no frame, but
those frames are not parked. On any other printer nothing changes: the macro never sends the
command there.

## 0.2.0

**In the Bespok3d store now**, beside the plugin, on the Testing channel, as a public beta: install
it from the app's store. Numbered 0.2.0 with the plugin and the camera on USB, so the three that
are installed together read the same. The macro is unchanged since 0.1.1.

## 0.1.1

**The project is called Layer Intervalometer now, without the B3.** The package's source and
licence links point at its new repository, https://github.com/Mauker1/Layer_Intervalometer; the
old ones still work, GitHub forwards them. Nothing else changed.

## 0.1.0

The first release: the `LI_PARK_SHOT` macro that moves the head out of the camera's way for a
picture, called from the slicer's Timelapse G-code at each layer change, and doing nothing unless
the Layer Intervalometer plugin has asked for a park.

**It parks every due layer, however short.** For pictures every few layers it now sets its own next
park each time it parks, instead of waiting for the plugin to ask again. Before, on layers shorter
than the plugin's turnaround, layers went by without a park and so without a picture. If the plugin
stops acknowledging its pictures, the macro stops parking after 3 parks, and the print goes on as
if nothing were armed. It needs plugin 0.1.0 to arm it this way; an older plugin arms it one park
at a time, as before.

The history before this release is in `CHANGELOG_DEV.md` in the repository.
