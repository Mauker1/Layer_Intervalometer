# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's box card: whether a box is found, what it is, the ways it fires, each a link to its
guide (`page_guide_links.py`), which of them fire and the infrared codes sent
(`page_outputs_view.py`, since 0.0.20), the faults a box on firmware 0.6.1 or later got past
since it started (since 0.0.27, `box_faults.py`; nothing for an older box or the USB camera
companion), and the serial devices the service looked at (listed in
the help card). Since 0.4.0 a camera on USB found beside a box gets a line of its own, and `usb`
among the ways it fires: both fire on every shot (`box_watch.py`). Since box firmware 0.5.0 each
infrared code is an output of its own
(`infrared:nikon`); the guide links are one per kind of output. Since 0.5.0 the card says whether
the companion has a camera open, and which, when the companion says so (companion 0.3.0,
`companion_camera.py`); with an older companion it keeps saying that only a test shot can tell.

What the box's states and answers read as is `page_box_texts.py`. The script part is function
declarations only, placed inside the page script's own scope (`page_script.py`), which calls
`showBox` with every `/status` it reads. A device's name is whatever its maker chose, so all of
it is written as text.
"""

from __future__ import annotations

from layer_intervalometer.page_outputs_view import OUTPUT_ROWS
from layer_intervalometer.page_radio_view import RADIO_LINES

BOX_CARD = """<details class="card fold box">
  <summary><h2>Box and outputs <span id="box-pill" class="pill idle">Asking...</span></h2></summary>
  <p id="box-state">Asking the service...</p>
  <p id="box-facts" class="hint"></p>
  <p id="box-faults" class="hint"></p>
  <p id="usb-camera-beside" class="hint"></p>
  <p class="hint">Fires through, each with its guide:</p>
  <p id="box-outputs" class="links"></p>
""" + RADIO_LINES + OUTPUT_ROWS + """</details>
"""

BOX_VIEW_SCRIPT = """  function lastFaultText(faults) {
    var parts = [];
    if (faults.name) { parts.push(faults.name); }
    if (faults.place) { parts.push(faults.place); }
    if (faults.at_ms !== null) {
      parts.push(Math.round(faults.at_ms / 1000) + " s after it started");
    }
    return parts.join(", ");
  }
  function faultsText(box) {
    var faults = box.state === "found" ? box.faults : null;
    if (!faults) { return ""; }
    if (faults.count === 0) { return "No faults since the box started."; }
    var counted = faults.count === 1 ? "1 fault" : faults.count + " faults";
    return "The box got past " + counted + " since it started, and kept going. The last: "
      + lastFaultText(faults) + ".";
  }
  function boxFacts(box) {
    var facts = [];
    if (box.board) { facts.push("board " + box.board); }
    if (box.firmware) { facts.push("firmware " + box.firmware); }
    if (box.port) { facts.push("port " + box.port); }
    if (box.detail) { facts.push(box.detail); }
    return facts.join("; ");
  }
  var COMPANION_BOARD = "usb-camera";
  function isUsbCamera(box) {
    return box.state === "found" && box.board === COMPANION_BOARD;
  }
  function cameraBesideTheBox(status) {
    var camera = status.usb_camera;
    return Boolean(camera) && isUsbCamera(camera) && !isUsbCamera(status.box)
      && status.box.state === "found";
  }
  function cameraOnUsbText(companion) {
    var camera = companion.camera;
    if (!camera) {
      return "The companion cannot tell whether a camera is plugged in until a shot: "
        + "take a test shot to see.";
    }
    if (camera.present) {
      return "Camera on USB: " + camera.model + ", plugged in and switched on.";
    }
    return "Camera on USB: none found. Plug the camera into the printer's USB and switch it on. "
      + "A camera that has gone to sleep leaves USB too: wake it, or give it a longer auto "
      + "power off.";
  }
  function cameraBesideText(status) {
    if (isUsbCamera(status.box)) { return cameraOnUsbText(status.box); }
    if (!cameraBesideTheBox(status)) { return ""; }
    return "The USB camera companion is installed too: a camera plugged into the printer's USB "
      + "fires with the box on every shot, unless Camera on USB is unticked under What fires on "
      + "each shot. " + cameraOnUsbText(status.usb_camera);
  }
  function outputKinds(outputs) {
    var kinds = [];
    outputs.forEach(function (output) {
      var kind = output.split(":")[0];
      if (kinds.indexOf(kind) < 0) { kinds.push(kind); }
    });
    return kinds;
  }
  function deviceText(device) {
    return device.name + ": " + (kindText[device.kind] || device.kind);
  }
  function showBoxPill(box) {
    var pill = document.getElementById("box-pill");
    pill.className = "pill " + (box.state === "found" ? "ok" : "warn");
    pill.textContent = box.state === "found" ? "Found" : "Not found";
  }
  function showBox(status) {
    var box = status.box;
    setText("box-state", stateText[box.state] || box.state);
    var facts = boxFacts(box);
    if (status.pinned_port_refused) {
      facts = facts + " The pinned port is refused: " + status.pinned_port_refused + ".";
    }
    setText("box-facts", facts);
    setText("box-faults", faultsText(box));
    setText("usb-camera-beside", cameraBesideText(status));
    followFaultCount(box);
    showBoxPill(box);
    showRadio(box);
    var outputsList = document.getElementById("box-outputs");
    var kinds = outputKinds(box.outputs || []);
    if (cameraBesideTheBox(status)) { kinds.push("usb"); }
    outputsList.replaceChildren.apply(outputsList, kinds.map(function (kind) {
      return OUTPUT_GUIDES[kind] ? guideLink(OUTPUT_GUIDES[kind]) : outputLabel(kind);
    }));
    var devices = status.serial_devices.map(deviceText);
    listItems("serial-devices", devices.length ? devices : ["None listed by name here."]);
  }
"""
