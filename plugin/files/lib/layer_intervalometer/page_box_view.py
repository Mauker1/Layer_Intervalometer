# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's box card: one row for each thing that fires a camera, the ways it fires, each a link
to its guide (`page_guide_links.py`), which of them fire and the infrared codes sent
(`page_outputs_view.py`, since 0.0.20), and the details of each device, folded.

Since 0.6.0 (his calls, 2026-12-11) the card is a row per device rather than a paragraph: the
box, the camera on USB when the USB camera companion is installed, and the phone when the box has
Bluetooth (`page_radio_view.py`). Each row leads with the device's name on a label whose dot
gives its state, then one line that says the state in words, so the colour is never all there
is to read; then at most a hint, and the faults the device got past since it started. "Found"
and "faults" stay on lines of their own rather than one colour, as two facts. The board,
firmware and port, the long lines of before, are folded under "Details".

What a box's states and answers read as is `page_box_texts.py`. The `/status` field `box` is what
the page shows as "the box": the companion when no box is found (`box_watch.py`). This card reads
the box out of it, and the companion from `usb_camera`. The camera on USB is named when the
companion says which camera it has open (companion 0.3.0, `companion_camera.py`); with an older
companion only a test shot can tell. The faults are `box_faults.py`, the companion's since
companion 0.4.0; the Faults card lists them (`page_faults_view.py`).

Since 0.7.0 the webcam has a row of its own (`page_webcam_view.py`), and the faults line under a
device can be cleared (his ask, 2026-12-14): Clear keeps what the device had counted
(`box_faults_cleared`, `usb_camera_faults_cleared`, `<count>:<at_ms>`), and the line stays away
until a fault after it. The Faults card keeps every fault all the same.

The script part is function declarations only, placed inside the page script's own scope
(`page_script.py`), which calls `showBox` with every `/status` it reads. A device's name is
whatever its maker chose, so all of it is written as text.
"""

from __future__ import annotations

from layer_intervalometer.page_outputs_view import OUTPUT_ROWS
from layer_intervalometer.page_radio_view import RADIO_LINES
from layer_intervalometer.page_webcam_view import WEBCAM_ROW

BOX_CARD = """<details class="card fold box">
  <summary><h2>Box and outputs <span id="box-pill" class="pill idle">Asking...</span></h2></summary>
  <div class="device-rows">
  <div class="device-row"><span id="box-label" class="pill idle">Box</span><div>
    <p id="box-state">Asking the service...</p>
    <p class="hint"><span id="box-faults"></span> <button id="box-faults-clear"
      class="link-button" type="button" hidden>Clear</button></p>
  </div></div>
  <div id="usb-row" class="device-row" hidden><span id="usb-label" class="pill idle">Camera on
    USB</span><div>
    <p id="usb-state"></p>
    <p id="usb-hint" class="hint"></p>
    <p class="hint"><span id="usb-faults"></span> <button id="usb-faults-clear"
      class="link-button" type="button" hidden>Clear</button></p>
  </div></div>
""" + WEBCAM_ROW + RADIO_LINES + """  </div>
  <p class="hint">Fires through, each with its guide:</p>
  <p id="box-outputs" class="links"></p>
""" + OUTPUT_ROWS + """  <details class="more"><summary>Details</summary>
  <p id="box-facts" class="hint"></p>
  <p id="usb-facts" class="hint"></p>
  </details>
</details>
"""

BOX_VIEW_SCRIPT = """  var COMPANION_BOARD = "usb-camera";
  var WEBCAM_BOARD = "webcam";
  var NO_BOX_REPORT = { state: "no-box" };
  function lastFaultText(faults) {
    return [faults.name, faults.place].filter(Boolean).join(", ");
  }
  function faultsMark(faults) {
    var at = faults.at_ms === null || faults.at_ms === undefined ? "" : faults.at_ms;
    return faults.count + ":" + at;
  }
  function faultsOf(device) {
    return device && device.state === "found" ? device.faults : null;
  }
  function faultsAreCleared(faults, clearedSetting) {
    return Boolean(faults) && faults.count > 0
      && savedSettings[clearedSetting] === faultsMark(faults);
  }
  function showFaultsLine(lineId, device, since, clearedSetting) {
    var faults = faultsOf(device);
    var cleared = faultsAreCleared(faults, clearedSetting);
    setText(lineId, cleared ? "" : faultsText(device, since));
    document.getElementById(lineId + "-clear").hidden = cleared || !faults || faults.count === 0;
  }
  function clearFaultsLine(device, clearedSetting) {
    var faults = faultsOf(device);
    if (!faults) { return; }
    var posted = {};
    posted[clearedSetting] = faultsMark(faults);
    postSettings(posted)
      .then(function (answer) {
        if (answer.error) { return; }
        rememberSaved(answer.settings, [clearedSetting]);
        if (lastStatus) { showBox(lastStatus); }
      })
      .catch(function (problem) { setText("state-line", problem.message); });
  }
  function faultsText(device, since) {
    var faults = faultsOf(device);
    if (!faults) { return ""; }
    if (faults.count === 0) { return "No faults since " + since + " started."; }
    var counted = faults.count === 1 ? "1 fault" : faults.count + " faults";
    return counted + " since " + since + " started, the last: " + lastFaultText(faults)
      + ". The Faults card has each one.";
  }
  function deviceFacts(who, device) {
    if (!device) { return ""; }
    var facts = [];
    if (device.board) { facts.push("board " + device.board); }
    if (device.firmware) { facts.push("version " + device.firmware); }
    if (device.port) { facts.push("port " + device.port); }
    if (device.detail) { facts.push(device.detail); }
    return facts.length ? who + ": " + facts.join("; ") + "." : "";
  }
  function isCompanion(device) {
    return Boolean(device) && device.board === COMPANION_BOARD;
  }
  function isUsbCamera(device) {
    return isCompanion(device) && device.state === "found";
  }
  function isWebcamDevice(device) {
    return Boolean(device) && device.board === WEBCAM_BOARD;
  }
  function webcamCanFire(status) {
    return webcamCanShoot(status.webcam);
  }
  function cameraBesideTheBox(status) {
    return isUsbCamera(status.usb_camera) && !isCompanion(status.box)
      && status.box.state === "found";
  }
  function boxOf(status) {
    return isCompanion(status.box) || isWebcamDevice(status.box) ? NO_BOX_REPORT : status.box;
  }
  function boxStateText(box, status) {
    if (box.state === "found") {
      return "Found: " + (box.board || "a box") + ", firmware " + box.firmware + ".";
    }
    if (box.state !== "no-box") { return stateText[box.state] || box.state; }
    return noBoxText(status);
  }
  function noBoxText(status) {
    var companionFound = status.usb_camera && status.usb_camera.state === "found";
    if (cameraOnUsbIsOpen(status.usb_camera)) {
      return "None plugged in. The camera on USB fires on its own.";
    }
    if (webcamCanFire(status)) {
      return "None plugged in. The webcam takes the pictures on its own.";
    }
    if (companionFound) { return "None plugged in. The camera on USB fires on its own."; }
    return stateText["no-box"];
  }
  function boxLabelState(box, status) {
    if (box.state === "found") { return "ok"; }
    var companionFound = status.usb_camera && status.usb_camera.state === "found";
    var otherFires = companionFound || webcamCanFire(status);
    return box.state === "no-box" && otherFires ? "idle" : "warn";
  }
  function showLabel(labelId, state) {
    document.getElementById(labelId).className = "pill " + state;
  }
  function showBoxRow(box, status) {
    showLabel("box-label", boxLabelState(box, status));
    setText("box-state", boxStateText(box, status));
    showFaultsLine("box-faults", box, "the box", "box_faults_cleared");
  }
  var NO_CARD_HINT = "Put a card in, with room and its write lock off. Until then each shot "
    + "counts as missed.";
  var USB_ASLEEP_HINT = "Plug it into the printer's USB and switch it on. A camera that has "
    + "gone to sleep leaves USB too: wake it, or give it a longer auto power off.";
  function usbRowParts(companion) {
    if (companion.state !== "found") {
      return ["warn", "The USB camera companion is installed but does not answer.",
        "It is looked for again every few seconds."];
    }
    var camera = companion.camera;
    if (!camera) {
      return ["idle", "Ready. Whether a camera is plugged in shows after a test shot.",
        "This USB camera companion is older than 0.3.0: update it to see the camera here."];
    }
    if (camera.present && camera.card === false) {
      return ["warn", camera.model + ", but with no card: the pictures are not kept.",
        NO_CARD_HINT];
    }
    if (camera.present) { return ["ok", camera.model + ", plugged in and switched on.", ""]; }
    return ["warn", "No camera found.", USB_ASLEEP_HINT];
  }
  function showUsbRow(companion) {
    document.getElementById("usb-row").hidden = !companion;
    if (!companion) { return; }
    var parts = usbRowParts(companion);
    showLabel("usb-label", parts[0]);
    setText("usb-state", parts[1]);
    setText("usb-hint", parts[2]);
    showFaultsLine("usb-faults", companion, "the companion", "usb_camera_faults_cleared");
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
  function showBoxPill(box, status) {
    var companion = status.usb_camera;
    var pill = document.getElementById("box-pill");
    var found = box.state === "found" || (Boolean(companion) && companion.state === "found")
      || webcamCanFire(status);
    pill.className = "pill " + (found ? "ok" : "warn");
    pill.textContent = found ? "Found" : "Not found";
  }
  function showOutputLinks(box, status) {
    var companion = status.usb_camera;
    var outputsList = document.getElementById("box-outputs");
    var kinds = box.state === "found" ? outputKinds(box.outputs || []) : [];
    if (companion && companion.state === "found") { kinds.push("usb"); }
    if (webcamCanFire(status)) { kinds.push("webcam"); }
    outputsList.replaceChildren.apply(outputsList, kinds.map(function (kind) {
      return OUTPUT_GUIDES[kind] ? guideLink(OUTPUT_GUIDES[kind]) : outputLabel(kind);
    }));
  }
  function showDetails(box, status) {
    var facts = deviceFacts("Box", box.state === "no-box" ? null : box);
    if (status.pinned_port_refused) {
      facts = facts + " The pinned port is refused: " + status.pinned_port_refused + ".";
    }
    setText("box-facts", facts);
    setText("usb-facts", deviceFacts("USB camera companion", status.usb_camera));
  }
  function showBox(status) {
    var box = boxOf(status);
    showBoxRow(box, status);
    showUsbRow(status.usb_camera);
    showRadio(box);
    showBoxPill(box, status);
    showOutputLinks(box, status);
    showDetails(box, status);
    followFaults(status);
    var devices = status.serial_devices.map(deviceText);
    listItems("serial-devices", devices.length ? devices : ["None listed by name here."]);
  }
  function startFaultLines() {
    document.getElementById("box-faults-clear").addEventListener("click", function () {
      if (lastStatus) { clearFaultsLine(boxOf(lastStatus), "box_faults_cleared"); }
    });
    document.getElementById("usb-faults-clear").addEventListener("click", function () {
      if (lastStatus) { clearFaultsLine(lastStatus.usb_camera, "usb_camera_faults_cleared"); }
    });
  }
"""
