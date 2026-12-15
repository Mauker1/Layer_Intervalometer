# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The box card's outputs (0.0.20, his calls of 2026-12-02): which kinds of output fire, and the
infrared codes the light sends, in the order sent. Saved with their own button, as the timer card
is, as the settings `outputs_off` and `infrared_codes` (`output_choice.py` makes the list a `fire`
carries). Since 0.0.26 the servo is a switch too, off until ticked: the setting `outputs_on` (his
call, 2026-12-03). Its switch sits in a group of its own inside the other switches' row, laid out
as one of them (`display: contents`), so the four wrap with the same spacing (his ask, the same
night: two rows of their own looked glued together).

The codes are a list of rows, each with its place (`page_code_order_view.py`): a row's box says
whether its code is sent, and the order is the rows' order. Since 0.0.21 they fold away under
"Infrared firing order", whose line shows the order while folded (his asks, 2026-12-02). The
outputs' own switches are a fold too, "What fires on each shot", beside it, not around it (0.0.23,
his call): open when a box is found, folded when the USB camera is, but still there to open, so the
choices for a box stay reachable (0.0.21 hid them, and with them every way to change them; his
report). Since 0.4.0 the camera on USB is a switch of its own, "Camera on USB" (`usb` in
`outputs_off`), on unless switched off: it fires beside the box on every shot. That fold is set
only when the found
device changes kind, so a fold opened by hand stays open between refreshes. One Save button under
both folds saves both. A box on firmware older than 0.5.0 fires everything it has whatever is chosen
here, and the note says so.

Since 0.7.0 the webcam is a switch too, off until ticked like the servo (`webcam` in
`outputs_on`), and where its pictures come from sits under the folds and is saved with them
(`webcam_snapshot_url`, `page_webcam_view.py`).

Function declarations and the card's own variables only, placed inside the page script's scope
before the saving script, which reads `OUTPUT_SETTINGS`, and after the code rows' script.
"""

from __future__ import annotations

from layer_intervalometer.page_webcam_view import WEBCAM_SOURCE_ROW

OUTPUT_ROWS = """  <div id="outputs-part" class="outputs-part">
  <details id="outputs-fold" class="more" open><summary>What fires on each shot</summary>
  <div id="outputs-off" class="switch-rows"><span id="outputs-on" class="switch-group"></span></div>
  </details>
  <details class="more"><summary>Infrared firing order
    <span id="infrared-order" class="hint"></span></summary>
  <ol id="infrared-codes" class="rows codes"></ol>
  <p class="hint">Drag a row, or type its place. Ticked codes are sent in this order.</p>
  </details>
""" + WEBCAM_SOURCE_ROW + """  <p id="outputs-note" class="hint"></p>
  <div class="buttons"><button id="save-outputs" class="btn primary" type="button" disabled>Save
    the outputs</button><span id="outputs-result" class="hint" aria-live="polite"></span></div>
  </div>
"""

OUTPUTS_VIEW_SCRIPT = """  var OUTPUT_SETTINGS = [
    "outputs_off", "outputs_on", "infrared_codes", "webcam_snapshot_url",
    "network_camera_kind", "network_camera_address", "network_camera_id",
    "network_camera_own_certificate"
  ];
  var OUTPUT_KINDS = [
    ["bluetooth", "Phone over Bluetooth"], ["cable", "Shutter cable"],
    ["infrared", "Infrared light"], ["usb", "Camera on USB"]
  ];
  var OPT_IN_KINDS = [["servo", "Servo"], ["webcam", "Webcam"]];
  function isOptIn(kind) {
    return OPT_IN_KINDS.some(function (optIn) { return optIn[0] === kind; });
  }
  var FIRMWARE_WITH_OUTPUT_LISTS = [0, 5, 0];
  function labelled(input, text) {
    var label = document.createElement("label");
    var words = document.createElement("span");
    words.textContent = text;
    label.append(input, words);
    return label;
  }
  function kindSwitch(kind) {
    var box = document.createElement("input");
    box.type = "checkbox";
    box.dataset.kind = kind[0];
    var label = labelled(box, kind[1]);
    label.dataset.kind = kind[0];
    return label;
  }
  function listValueOf(name) {
    if (name === "outputs_off") {
      return OUTPUT_KINDS.map(function (kind) { return kind[0]; }).filter(function (kind) {
        return !fieldOf(name).querySelector("input[data-kind=" + kind + "]").checked;
      });
    }
    if (name === "outputs_on") {
      return OPT_IN_KINDS.map(function (kind) { return kind[0]; }).filter(function (kind) {
        return fieldOf(name).querySelector("input[data-kind=" + kind + "]").checked;
      });
    }
    return codeRows().filter(function (row) {
      return row.querySelector(".code-sent").checked;
    }).map(function (row) { return row.dataset.code; });
  }
  function fillList(name, value) {
    if (name === "outputs_off") {
      fieldOf(name).querySelectorAll("input[data-kind]").forEach(function (box) {
        if (isOptIn(box.dataset.kind)) { return; }
        box.checked = value.indexOf(box.dataset.kind) < 0;
      });
      return;
    }
    if (name === "outputs_on") {
      fieldOf(name).querySelectorAll("input[data-kind]").forEach(function (box) {
        box.checked = value.indexOf(box.dataset.kind) >= 0;
      });
      return;
    }
    var rows = codeRows();
    var chosen = value.map(function (code) {
      return rows.filter(function (row) { return row.dataset.code === code; })[0];
    }).filter(Boolean);
    var rest = rows.filter(function (row) { return chosen.indexOf(row) < 0; });
    chosen.concat(rest).forEach(function (row) {
      row.querySelector(".code-sent").checked = chosen.indexOf(row) >= 0;
      codeList.appendChild(row);
    });
    codesMoved();
  }
  function takesOutputLists(box) {
    if (isUsbCamera(box)) { return false; }
    var numbers = String(box.firmware || "").split(".").map(Number);
    var known = FIRMWARE_WITH_OUTPUT_LISTS;
    for (var place = 0; place < known.length; place += 1) {
      if ((numbers[place] || 0) !== known[place]) { return (numbers[place] || 0) > known[place]; }
    }
    return true;
  }
  function outputsNoteText(box) {
    if (isWebcamDevice(box) && !webcamIsTicked()) {
      return "Only the webcam is found: tick Webcam for it to take pictures.";
    }
    if (isWebcamDevice(box)) {
      return "Only the webcam is found: its switch is the one that counts until a box is.";
    }
    if (box.state !== "found") { return "Saved for the next box found."; }
    if (isUsbCamera(box)) {
      return "Only the USB camera companion is found: its switch is the one that counts until a "
        + "box is.";
    }
    if (!takesOutputLists(box)) {
      return "This box's firmware " + box.firmware + " fires everything it has, and Nikon's code " +
        "only. Firmware 0.5.0 and later follow these choices.";
    }
    return "";
  }
  var outputsFoldedForCamera = null;
  function settleOutputsFold(box) {
    var forCamera = isUsbCamera(box);
    if (forCamera === outputsFoldedForCamera) { return; }
    outputsFoldedForCamera = forCamera;
    document.getElementById("outputs-fold").open = !forCamera;
  }
  function showOutputs(status) {
    var box = status.box;
    settleOutputsFold(box);
    var kinds = (box.outputs || []).map(function (output) { return output.split(":")[0]; });
    if (cameraBesideTheBox(status)) { kinds.push("usb"); }
    if (webcamCanFire(status) && !isWebcamDevice(box)) { kinds.push("webcam"); }
    document.querySelectorAll("#outputs-fold label[data-kind]").forEach(function (label) {
      var lacking = box.state === "found" && kinds.indexOf(label.dataset.kind) < 0;
      label.classList.toggle("lacking", lacking);
      label.title = lacking ? "This box does not have it." : "";
    });
    setText("outputs-note", outputsNoteText(box));
  }
  fieldOf("outputs_on").before.apply(fieldOf("outputs_on"), OUTPUT_KINDS.map(kindSwitch));
  fieldOf("outputs_on").append.apply(fieldOf("outputs_on"), OPT_IN_KINDS.map(kindSwitch));
  document.getElementById("save-outputs").addEventListener("click", function (event) {
    saveSettings(OUTPUT_SETTINGS, event.currentTarget, "outputs-result");
  });
"""
