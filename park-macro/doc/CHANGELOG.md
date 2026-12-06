# Changelog: Layer Intervalometer, park the head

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
