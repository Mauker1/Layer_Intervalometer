# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the box's states and answers read as on the page, as the script's lookup tables.

Placed at the top of the page script's own scope (`page_script.py`); the print view uses
`outputResultWords` too, to word a missed shot's reason. Since box firmware 0.4.1 an output that
raised answers `error-<name>`, worded here with the error's name. The USB camera companion
(DESIGN.md section 4.8) answers with an output of its own, `usb`, and three reasons of its own;
since 0.6.1 a fourth, `no-card` (companion 0.4.1).
Since box firmware 0.5.0 an output may be one infrared code (`infrared:canon`), worded by
`outputLabel`, and an output the box lacks answers `not-on-this-board`.

Since 0.2.1 an error is worded by what hit it: on the `usb` output that is the camera, through
gphoto2, not a box. `gphoto2-6`, gphoto2's "unsupported operation", is a camera that will not take
a picture when asked over USB as it is: it needs a box, or, on many Canon compacts, CHDK (since
0.3.4; a tester's ELPH 170 IS gives it when started without CHDK).
"""

from __future__ import annotations

BOX_TEXTS_SCRIPT = """  var stateText = {
    "found": "Box found.",
    "no-box": "No box found.",
    "not-answering": "A device that may be a box does not answer.",
    "box-at-prompt": "The box's program has stopped: it answers from its MicroPython prompt.",
    "not-a-box": "A device answered, but not as a box.",
    "unknown-firmware": "A box answered, with a firmware this version does not know.",
    "could-not-open": "A port that may be a box could not be opened.",
    "serial-unsupported": "This printer's Python cannot open serial ports."
  };
  var kindText = {
    "klipper": "the printer's own, never opened",
    "box-candidate": "may be a box",
    "other": "not a box name, never opened"
  };
  var shotOutcomeText = {
    "fired": "Fired.",
    "no-box": "No box is found right now, so nothing was fired.",
    "no-answer": "The box did not answer, so it was let go; it is looked for again shortly.",
    "nothing-chosen": "Nothing was fired: every output this box has is switched off."
  };
  var OUTPUT_LABELS = {
    "bluetooth": "phone", "cable": "cable", "infrared": "infrared", "servo": "servo",
    "usb": "USB camera", "webcam": "webcam"
  };
  function outputLabel(output) {
    var parts = output.split(":");
    var kind = OUTPUT_LABELS[parts[0]] || parts[0];
    return parts[1] ? kind + " (" + parts[1] + ")" : kind;
  }
  var FAILED_RESULT_PREFIX = "error-";
  function outputResultWords(result, output) {
    if (outputResultText[result]) { return outputResultText[result]; }
    if (result.indexOf(FAILED_RESULT_PREFIX) !== 0) { return result; }
    var error = result.slice(FAILED_RESULT_PREFIX.length);
    if (errorText[error]) { return errorText[error]; }
    var whoFailed = { usb: "the camera", webcam: "the webcam" }[output] || "the box";
    return whoFailed + " hit an error firing it (" + error + ")";
  }
  var errorText = {
    "gphoto2-6": "this camera does not take a picture when asked over USB (gphoto2-6): "
      + "it needs a box, or CHDK on a Canon compact"
  };
  var outputResultText = {
    "ok": "sent",
    "no-phone": "no phone is connected to the box",
    "not-encrypted": "a phone is connected, but the link is not encrypted yet",
    "send-failed": "the box's radio would not send",
    "radio-starting": "the box's radio was still starting",
    "radio-not-started": "the box's radio did not start",
    "still-sending": "the infrared light was still sending when the box answered",
    "no-camera": "no camera is connected to the printer by USB",
    "no-card": "the camera on USB has no card, so the picture was not kept",
    "slow": "the camera had not confirmed the shot; check its card before trying again",
    "busy": "the camera was still busy with the shot before",
    "not-on-this-board": "this box does not have it",
    "no-webcam": "no webcam is plugged in, and no snapshot address is chosen",
    "webcam-busy": "another program streams the webcam: choose its snapshot address",
    "disk-full": "the printer's disk is nearly full, so the picture was not kept"
  };
"""
