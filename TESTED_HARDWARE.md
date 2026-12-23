# Tested hardware

Every camera, phone, printer, slicer and box Layer Intervalometer has been tried with so far, and
how each one fired. **Yes** means it was tried and worked, **no** that it was tried and did not,
and **not tried** that nobody has tried it yet. Each result was seen once, on the hardware named,
so a "yes" is a good sign for a similar body, not a promise.

"Sent" means something different for each way of firing: only a camera on USB through CHDK
confirms that the picture was saved ([GUIDE section 8](GUIDE.md#8-use-it)).

Tried something not listed here, or got a different result? Tell us, good or bad, as an
[issue](https://github.com/Mauker1/Layer_Intervalometer/issues) or a pull request that adds a row.

## Cameras

| Camera | Shutter cable | Infrared | Servo | Camera on USB | Notes |
| --- | --- | --- | --- | --- | --- |
| Nikon D7000 | yes | yes, Nikon's code, up to 3.8 m, front or rear receiver | not tried | yes, on a computer and on a U1 | On autofocus it can hold a shot for up to a minute: use manual focus. Its remote mode times out (setting c5). |
| Nikon D3100 | yes (the Christmas tree timelapse) | no receiver on this body | not tried | yes on a computer; on a U1 not confirmed (one try did not fire, card not checked) | |
| Canon EOS 1000D (Rebel XS) | yes | not tried | not tried | yes, on a computer and on a U1 | |
| Canon PowerShot ELPH 170 IS (IXUS 170) | no socket | not tried | not tried | **with CHDK**: yes (CHDK 1.7.0, firmware 1.00A, on a U1; Cameron Condry's). Without CHDK: no (no remote capture, `gphoto2-6`) | Through CHDK a shot is confirmed once saved, 4.5 to 6 s: set the park wait to about 6 s. No picture on the page through CHDK (companion 0.4.2): the camera library loses each new file, so reads after the first fail with `gphoto2-108`; the pictures are on its card. |

## Webcams

Read by the plugin itself since 0.7.0.

| Webcam | Printer | Read directly | Through the program streaming it | Notes |
| --- | --- | --- | --- | --- |
| Logitech HD Pro Webcam C920 | Snapmaker U1 | yes, by the step 0 probe: 1080p MJPG, about 0.4 s and 9 MB a picture | yes, Camera HW Accel's `/webcam2/snapshot.jpg`, 12 to 25 ms | Plugin 0.7.1: test shots kept and shown on the page; on parked prints every picture showed the head over the print, HW Accel's snapshot answering the first ask late (2026-12-14). Plugin 0.7.2 asks twice: a parked print through HW Accel's snapshot, every picture parked; and a whole parked print with HW Accel's USB stream stopped, the plugin opening the webcam itself, every picture parked (2026-12-14). HW Accel 0.1.11 starts its stream only for a webcam plugged in at boot. |
| Logitech C270 | Ender 2 Pro (Klipper, Raspberry Pi 4) | not tried | yes, crowsnest's ustreamer (`http://127.0.0.1:8080/snapshot`), 640 x 480 | Plugin 0.7.3, standalone install: the plugin found ustreamer by its command line and asked its snapshot; test shots kept (2026-12-15). |
| The Ender 2 Pro's C270, as a network camera | Snapmaker U1 | | yes, Mainsail's snapshot address of the other printer (`http://<printer>/webcam/?action=snapshot`) | Plugin 0.7.3, as "an address of my own": test shots kept with the other printer's view (2026-12-15). ustreamer itself answers only on its own printer's loopback; Mainsail's web server is what serves it to the network. |
| UniFi G4 Bullet, through UniFi Protect | Snapmaker U1 | | yes, the console's snapshot (Protect 7.4.114), 2688 x 1512 | Plugin 0.8.0: test shot (2026-12-16). Picture at most about 0.7 s old (step 0, DESIGN.md 4.12). |
| UniFi G3 Instant, through UniFi Protect | Snapmaker U1 | | yes, the console's normal snapshot, 640 x 360 (full HD refused) | Plugin 0.8.0: test shot, and a parked print with every picture parked (2026-12-17). |
| Third-party cameras adopted into UniFi Protect (three) | Snapmaker U1 | | two of three: the console's normal snapshot (full HD refused) | Plugin 0.8.0 (2026-12-16). The third has no picture in the console (500): a miss that says so. |
| UniFi G3 Instant, through Home Assistant | Snapmaker U1 | | yes, Home Assistant's UniFi Protect integration, 640 x 360 on every channel | Plugin 0.8.0: test shot (2026-12-17). Home Assistant at `http://<address>` on port 80, a user that is not an administrator. |
| TP-Link Tapo C100, through Home Assistant | Snapmaker U1 | | yes, Home Assistant's Generic Camera over RTSP (no still image exists for Tapo), 1920 x 1080 | Plugin 0.8.0: test shot and a parked print (2026-12-17). A picture is taken about 2.1 s after the ask and comes back after about 2.5 s: at the park's 1.5 s wait the head was leaving, at 3.5 s every picture was parked. The Webcam row names the wait. |

Infrared codes for Canon, Pentax and Sony are sent the same way as Nikon's, but none has been tried
on one of their cameras yet.

## Phones

All over Bluetooth, the box pressing volume up in the phone's camera app.

| Phone | Result |
| --- | --- |
| Samsung Galaxy S23 Ultra | yes |
| iPhone 17 Pro | yes |

## Printers

| Printer | Install | What was run |
| --- | --- | --- |
| Snapmaker U1 with Bespok3d | the Bespok3d store | prints by layer and by time, parked pictures, the U1's own timelapse parked, the timer, every output, a camera on USB |
| Snapmaker U1, stock firmware | the standalone install | install, start at boot, uninstall |
| Ender 2 Pro, Klipper and Mainsail on a Raspberry Pi 4 | the standalone install | install, parked prints, uninstall |

## Slicers

For parked pictures, with `LI_PARK_SHOT LAYER={layer_num}` in the Timelapse G-code.

| Slicer | Result |
| --- | --- |
| Snapmaker Orca 2.4.2 and 2.4.3 | yes, every due layer parked, the empty bed first. For the head to go straight on after a picture, the filament's Z hop type must not be "Slope" ([GUIDE section 9](GUIDE.md#9-move-the-head-out-of-the-way-parked-pictures)) |
| OrcaSlicer 2.5.3 (mainline) | yes with park macro and plugin 0.3.3 or newer; it calls the macro after each layer, so the first parked picture shows the first layer printed |

## Boxes

| Board | What fired |
| --- | --- |
| XIAO ESP32-C3 on the carrier board (perfboard) | cable, infrared, servo (an MG90S), Bluetooth, the button, the status light |
| XIAO ESP32-C3 on the printed carrier board, version 1 | cable, infrared and servo, from its button; the status light |
| XIAO ESP32-C3 on a commercial trigger shield | cable |
| ESP32-S3 and ESP32-C5 development boards | Bluetooth |

A servo runs from the printer's USB: on a U1 with no powered hub, an MG90S made the box restart on
a shot. Use a powered hub for the servo.
