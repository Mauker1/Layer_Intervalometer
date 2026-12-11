# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "Faults" card (since 0.0.27, "Box faults" until 0.6.0), folded on every screen as the
guides are: the faults the box and the USB camera companion got past, newest first in one list,
each marked with which of them it came from and with its traceback folded under it, and an "Ask
now" button that asks both.

It reads `./box/faults` when the page opens and whenever the count of either changes, and posts
to `./box/faults/ask` on the button (`box_faults.py`, `fault_history.py`). It takes the place of
reading `faults.txt` off the box with mpremote (his calls, 2026-11-30 and 2026-12-05). Since 0.6.0
the companion's faults are kept in the same list (companion 0.4.0; his calls, 2026-12-11: one card
for both). With no companion installed the card says what it takes to get them, and links to the
Camera on USB guide; a companion older than 0.4.0 is asked to be updated. A traceback is whatever
the box or the companion wrote, so it is set as text, never as markup.

Function declarations only, placed inside the page script's own scope; `startFaults` is called
once when the script starts, and `followFaults` with every `/status` read.
"""

from __future__ import annotations

FAULTS_CARD = """<details id="faults-card" class="card guide">
  <summary><h2>Faults</h2></summary>
  <p class="hint">Faults the box and the USB camera companion got past and kept going, newest
    first. They stay on the printer after either is unplugged or stopped. A box on firmware older
    than 0.6.1 does not tell them.</p>
  <p id="faults-no-companion" class="hint" hidden>Faults of a camera on USB are told by the USB
    camera companion, layer-intervalometer-usb, from the Bespok3d store: <span
    id="faults-usb-guide"></span>.</p>
  <p id="faults-old-companion" class="hint" hidden>This USB camera companion is older than 0.4.0
    and does not tell its faults: update it.</p>
  <div class="buttons"><button id="ask-faults" class="btn" type="button">Ask now</button><span
    id="ask-faults-result" class="hint" aria-live="polite"></span></div>
  <p id="faults-problem" class="hint"></p>
  <ul id="fault-history" class="rows"></ul>
</details>
"""

FAULTS_VIEW_SCRIPT = """  var faultCountsShown = null;
  var FAULT_SOURCES = { "usb-camera": ["USB camera", "the companion"] };
  function faultSource(fault) {
    return FAULT_SOURCES[fault.board] || ["Box", "the box"];
  }
  function faultHeading(fault) {
    var source = faultSource(fault);
    var parts = [source[0] + (fault.firmware ? " " + fault.firmware : "")];
    parts.push(new Date(fault.seen_at * 1000).toLocaleString());
    parts.push("fault " + fault.count + " since " + source[1] + " started");
    if (fault.name) { parts.push(fault.name); }
    if (fault.place) { parts.push(fault.place); }
    if (fault.at_ms !== null) {
      parts.push(Math.round(fault.at_ms / 1000) + " s after it started");
    }
    return parts.join(", ");
  }
  function faultItem(fault) {
    var item = document.createElement("li");
    var heading = document.createElement("p");
    heading.textContent = faultHeading(fault);
    item.appendChild(heading);
    if (!fault.trace) { return item; }
    var folded = document.createElement("details");
    var summary = document.createElement("summary");
    summary.textContent = "Traceback";
    var trace = document.createElement("pre");
    trace.className = "trace";
    trace.textContent = fault.trace;
    folded.appendChild(summary);
    folded.appendChild(trace);
    item.appendChild(folded);
    return item;
  }
  function showFaultHistory(answer) {
    var list = document.getElementById("fault-history");
    var faults = answer.faults || [];
    list.replaceChildren.apply(list, faults.map(faultItem));
    if (!faults.length) { listItems("fault-history", ["None seen yet."]); }
    setText("faults-problem", answer.problem || "");
  }
  function loadFaults() {
    fetch("./box/faults", { cache: "no-store", credentials: "same-origin" })
      .then(jsonOf)
      .then(showFaultHistory)
      .catch(function (problem) { setText("faults-problem", problem.message); });
  }
  var NOT_TOLD = {
    "box_faults": "this box's firmware does not tell its faults",
    "usb_camera_faults": "this USB camera companion does not tell its faults"
  };
  function askedText(answer) {
    if (answer.outcome !== "asked") {
      return "Neither a box nor the USB camera companion is found.";
    }
    var silent = Object.keys(NOT_TOLD).filter(function (key) {
      return key in answer && !answer[key];
    });
    if (!silent.length) { return "Asked."; }
    return "Asked: " + silent.map(function (key) { return NOT_TOLD[key]; }).join("; ") + ".";
  }
  function askFaults() {
    var button = document.getElementById("ask-faults");
    button.disabled = true;
    fetch("./box/faults/ask", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function (answer) {
        setText("ask-faults-result", askedText(answer));
        showFaultHistory(answer);
      })
      .catch(function (problem) { setText("ask-faults-result", problem.message); })
      .finally(function () { button.disabled = false; });
  }
  function faultCount(device) {
    return device && device.state === "found" && device.faults ? device.faults.count : 0;
  }
  function showFaultSources(companion) {
    var guide = document.getElementById("faults-usb-guide");
    if (!guide.firstChild) { guide.appendChild(guideLink("usb", "see Camera on USB")); }
    document.getElementById("faults-no-companion").hidden = Boolean(companion);
    document.getElementById("faults-old-companion").hidden = !companion
      || companion.state !== "found" || "faults" in companion;
  }
  function followFaults(status) {
    var box = isCompanion(status.box) ? null : status.box;
    showFaultSources(status.usb_camera);
    var counts = faultCount(box) + "/" + faultCount(status.usb_camera);
    if (counts === faultCountsShown) { return; }
    var firstLook = faultCountsShown === null;
    faultCountsShown = counts;
    if (!firstLook) { loadFaults(); }
  }
  function startFaults() {
    document.getElementById("ask-faults").addEventListener("click", askFaults);
    loadFaults();
  }
"""
