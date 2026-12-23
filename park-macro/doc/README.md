# Layer Intervalometer: park the head

The Klipper macro `LI_PARK_SHOT`, which moves the head out of the camera's way for each picture
taken by Layer Intervalometer, and lets the print go on from there.

## Setting it up

1. Install this package. It restarts Klipper once, so not during a print. Without Bespok3d, the
   standalone installer of Layer Intervalometer places the same file when you answer yes to its
   park question.
2. In your slicer's printer settings, put this line in "Timelapse G-code" (Snapmaker Orca and
   Orca Slicer have the field; it is empty by default). The same line for both, with 0.3.3 and
   Layer Intervalometer 0.3.3 or newer:

   ```
   LI_PARK_SHOT LAYER={layer_num}
   ```

3. For the last picture, of the finished part, to be parked too, put this line at the very top
   of "Machine end G-code", before anything there moves the head or the bed (Layer
   Intervalometer 0.0.17 or newer):

   ```
   LI_PARK_SHOT LAYER={total_layer_count}
   ```

4. On Layer Intervalometer's page, switch on "Move the head out of the way for each picture",
   and set where the head goes.
5. On a Snapmaker U1, with 0.3.2 or newer: take the stock `TIMELAPSE_TAKE_FRAME` out of the
   slicer's "Before layer change G-code". The macro takes that frame now (see below).

**Print sequence "by object" is not tested and not supported for now:** keep the slicer's print
sequence "by layer" while using Layer Intervalometer. "By object" prints each part to the top
before starting the next, so layer numbers repeat per part and the pictures and parks follow
layers that are not the print's.

## What it does

The slicer calls the macro at every layer change. Unless Layer Intervalometer has asked for a
park, it parks nothing. When a picture is due, the plugin arms the macro for that layer; at that
layer's change the macro lifts the head by the lift set on the page (no higher than the printer
allows), moves it to the park spot, waits for it to arrive, tells the plugin the head is parked,
waits for the picture, and then either leaves the head at the spot for the slicer to move on
(since 0.4.0, with Layer Intervalometer 0.9.1 or newer, its default) or moves it back to where it
was. The plugin fires the camera while the head waits at the spot.

It never retracts or unretracts: the slicer has already retracted when it calls the macro, and
unretracts by itself before the next layer. A slicer that does not retract before its timelapse
G-code may leave a small blob where the head left the print.

**Since 0.1.0, for pictures every few layers, the macro arms itself**: each time it parks, it sets
its next park, the next due layer, so a print of very short layers is parked at every due layer
however quickly the plugin answers. The plugin acknowledges each picture it takes; if it stops,
the macro stops arming itself after 3 parks with no picture, and the print goes on unparked. The
plugin disarms the macro when the print ends. With plugin 0.0.x, or for pictures by time, it parks
once per request, as before. A park that was asked for and never reached is dropped at the next
print.

**Since 0.3.3, each call notes its layer.** Snapmaker Orca calls the macro inside the layer change
with the layer about to start; mainline OrcaSlicer calls it at the end of the layer with the layer
just printed, and has no call before the first layer. The moment is the same, the numbers one
apart. Layer Intervalometer 0.3.3 arms the park for the call after the last one noted, so one
line works in both. In a mainline OrcaSlicer file the first picture shows the first layer printed,
not the empty bed: there is no call before it.

**Since 0.3.0 (published as 0.3.2), on a Snapmaker U1, the macro takes the frames of the printer's own timelapse.**
While the print has the built-in timelapse switched on:

- with Layer Intervalometer 0.3.2 or newer and its parked pictures on, the macro parks at every
  call, so at every layer, and takes the built-in frame with the head at the spot, 1.5 s after
  it has arrived (during a print the U1's camera shows the head as it was up to about a second
  earlier); a park the plugin did not ask for fires no picture of your camera and waits half a
  second instead of the page's wait;
- with Layer Intervalometer 0.6.3 or newer, its page chooses: that (every frame parked, the
  default), only the frames on a layer it parks for a picture, or, with this package at 0.3.4 or
  newer, none: every built-in frame where the head is, taken before any park;
- otherwise (parking off, the plugin stopped or not installed) it takes the frame where the head
  is, with no move and no wait, exactly as the stock `TIMELAPSE_TAKE_FRAME` line does, so the
  built-in video is as it was.

**It makes the print longer:** while the built-in timelapse records, every layer parks, about
4.5 s a layer (300 layers, about 23 minutes). To skip it for one print, switch parking off on
Layer Intervalometer's page, choose to park only on picture layers or never (plugin 0.6.3), or
start the print with the built-in timelapse off; no reslice.

**After the last picture the head stays where it is** (since 0.3.4). The End G-code's call,
`LAYER={total_layer_count}`, is known by its layer reaching the print's layer count; after its
park the macro puts the G-code state back without taking the head back to the print, since the
End G-code moves it away next.

**Straight on after a park** (since 0.4.0). By default the head used to go back to where it
left the print, and only then did the slicer take it on to where the next layer starts. On a
print with a prime tower placed to catch the ooze, that meant the head passed over the print
first, and a drop could land there. With `return_to_print` at 0, set by Layer Intervalometer 0.9.1
or newer when its page says "straight on", the macro takes the lift off at the spot, puts the
G-code state back and leaves the head there, at the height the slicer expects, and the slicer's
next lines take it straight on (a print in relative coordinates, G91, goes back as before): Snapmaker Orca writes a
Z move and a travel to an absolute X and Y after the line, before it extrudes again. A slicer
that extrudes right after the line, with no travel first, needs "back to the print". With the
filament's Z hop type on "Slope", as some stock profiles set it, the slicer's first move goes back
over the print: set it to "Spiral" (the guide's section 9 says where). The macro's
own default is 1, back to the print, so this package alone changes nothing.

**Before you uninstall this package**, put `TIMELAPSE_TAKE_FRAME` back in the slicer's "Before
layer change G-code", take the `LI_PARK_SHOT` lines out, and slice again: without the macro the
built-in video would get no frames, and a file sliced with `LI_PARK_SHOT` can stop when it reaches
that line. The guide's section 9 has the steps.

The stock line can stay without losing a frame (the printer drops a second request within a
second), but on parked layers its frame comes first and is not parked: take it out. On any other
printer the macro never sends `TIMELAPSE_TAKE_FRAME` and works as in 0.2.0.
