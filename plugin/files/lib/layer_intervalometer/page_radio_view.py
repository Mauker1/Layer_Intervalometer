# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The box card's Bluetooth line, and its "Forget paired phones" button (since 0.0.13).

A box on firmware 0.4.0 or later says, every few seconds, what its radio is doing and the name a
phone lists it under (`box_radio.py`). An older box says nothing about it, and the line then says
so instead of guessing. The cable and the infrared light have no such line: nothing on today's
boards can tell whether a plug is in or a light is fitted, only that the board has the output.

Since 0.0.24 a box on firmware 0.5.1 or later whose radio would not start says so, and that the
cable and the infrared light still fire (since 0.0.26 the line says its other outputs, the servo
included). Since 0.0.25 a box on 0.5.2 or later says its radio is
still starting for its first seconds.

Hidden for the USB camera companion (0.0.21): it has no radio, and "this box's firmware does
not say" was wrong for it. Since 0.6.0 it is a row of the box card, labelled "Phone"
(`page_box_view.py`), shown while a box is found, so its line no longer starts "Bluetooth:".

Forgetting is two presses, the second within a few seconds, because it cannot be undone from
here: every paired phone has to pair again, after removing the box from its own Bluetooth list.
Function declarations only, placed inside the page script's own scope.
"""

from __future__ import annotations

RADIO_LINES = """  <div id="radio-part" class="device-row" hidden><span id="phone-label"
    class="pill idle">Phone</span><div>
    <p id="box-radio"></p>
    <div class="buttons"><button id="forget-phones" class="btn" type="button" disabled>Forget
      paired phones</button><span id="forget-result" class="hint" aria-live="polite"></span></div>
  </div></div>
"""

RADIO_VIEW_SCRIPT = """  var CONFIRM_WINDOW_MS = 5000;
  var forgetArmedUntil = 0;
  function radioText(radio) {
    if (!radio) {
      return "This box's firmware does not say whether a phone is connected (0.4.0 and later do).";
    }
    var listed = "\\u201c" + radio.name + "\\u201d";
    if (radio.bluetooth === "encrypted") { return "A paired phone is connected."; }
    if (radio.bluetooth === "connected") { return "A phone is connecting."; }
    if (radio.bluetooth === "starting") {
      return "Bluetooth is starting. The box switches its radio on a few seconds after it is "
        + "plugged in.";
    }
    if (radio.bluetooth === "not-started") {
      return "The box's radio did not start this time. Its other outputs still "
        + "fire. Unplug the box and plug it in again, on another USB port if it keeps "
        + "happening.";
    }
    if (radio.bluetooth === "silent") {
      return "Not advertising. Unplug the box and plug it in again.";
    }
    if (radio.paired) {
      return "Waiting for its paired phone, listed as " + listed + ".";
    }
    return "Ready to pair, listed as " + listed + ".";
  }
  var PHONE_STATES = { "encrypted": "ok", "not-started": "warn", "silent": "warn" };
  function showRadio(box) {
    var hasRadio = box.state === "found"
      && (Boolean(box.radio) || (box.outputs || []).indexOf("bluetooth") >= 0);
    document.getElementById("radio-part").hidden = !hasRadio;
    var radio = box.state === "found" ? box.radio : null;
    setText("box-radio", box.state === "found" ? radioText(radio) : "");
    showLabel("phone-label", (radio && PHONE_STATES[radio.bluetooth]) || "idle");
    var canForget = Boolean(radio) && (radio.paired || radio.bluetooth === "encrypted");
    document.getElementById("forget-phones").disabled = !canForget;
  }
  function forgottenText(answer) {
    if (answer.outcome === "forgotten") {
      return "Forgotten. On each phone, also remove the box from its Bluetooth list before "
        + "pairing again.";
    }
    if (answer.outcome === "not-supported") { return "This box's firmware cannot forget phones."; }
    return "No box is found right now.";
  }
  function forgetPhones() {
    var button = document.getElementById("forget-phones");
    if (Date.now() > forgetArmedUntil) {
      forgetArmedUntil = Date.now() + CONFIRM_WINDOW_MS;
      setText("forget-result", "Press again within 5 seconds to forget every paired phone.");
      return;
    }
    forgetArmedUntil = 0;
    button.disabled = true;
    fetch("./box/forget-phones", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function (answer) { setText("forget-result", forgottenText(answer)); })
      .catch(function (problem) { setText("forget-result", problem.message); })
      .finally(refresh);
  }
  document.getElementById("forget-phones").addEventListener("click", forgetPhones);
"""
