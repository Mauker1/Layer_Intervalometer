# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's print card: what the printer is doing, a bar of its layers, and the shots of the
newest print, counted (his call for 0.0.10: counts and a layer bar; a strip of each shot waits
for the timeline screen). Once that print is over its counts stay, under "Last print" and how it
ended, until the next print starts: the picture at the end is counted after the printer already
says complete, so a card that emptied then would never show it. The last few prints are
`page_prints_view.py`. Since 0.4.2 the card shows that print's count per output too, the badges
of the recent prints card, so they can be seen without scrolling (his call, 2026-12-10). Since
0.6.0 a camera on USB's latest picture is a row of this card, under the counts
(`page_picture_view.py`; his calls, 2026-12-11). Since 0.6.1 a Clear button empties the card of
a finished print and of the pictures kept so far, and a test shot clears it too, so an old print's
picture is never taken for the test shot's (his call, 2026-12-11). The server keeps the time
(`print_card_cleared_at`, the printer's clock); Recent prints keeps the print.

Since 0.6.3 (his calls, 2026-12-13, on a tester's report) the card says when the printer's own
timelapse is recording the print too, and how its frames are parked (the choice in the plan card,
`page_park_view.py`), and on a printer that has one it links to Fluidd's Timelapse page, where its
videos are (Fluidd routes by hash, so the page is `/#/timelapse`, reached as `../#/timelapse`
from this page's own `/layer-intervalometer/`: the page never names an absolute path).

Function declarations only, placed inside the page script's own scope (`page_script.py`), which
calls `showPrint` with every `/status` it reads. Like the rest of the page it writes text, never
markup: a file name is whatever the slicer or the person chose.
"""

from __future__ import annotations

from layer_intervalometer.page_picture_view import PICTURE_ROW

NOW_CARD = """<section class="card now">
  <h2 id="now-title">Now printing</h2>
  <p id="print-state">Asking the service...</p>
  <div class="progress" aria-hidden="true"><span id="layer-bar"></span></div>
  <div class="stats">
    <div class="stat"><b id="now-asked">0</b><span>shots asked</span></div>
    <div class="stat"><b id="now-sent">0</b><span>sent</span></div>
    <div class="stat"><b id="now-missed">0</b><span>missed</span></div>
  </div>
  <div id="now-tallies" class="tallies" hidden></div>
  <p id="now-builtin" class="hint" hidden></p>
  <p id="now-missed-why" class="notice" hidden></p>
  <p id="now-hint" class="hint">Counts of the print being followed. Sent means the box passed it
    on.</p>
  <p id="builtin-videos" class="hint" hidden>The printer's own timelapse videos are in Fluidd:
    <a href="../#/timelapse" target="_blank" rel="noopener">open its Timelapse page</a>.</p>
  <div id="clear-row" class="buttons" hidden><button id="clear-print-card" class="btn"
    type="button">Clear</button><span id="clear-result" class="hint"
    aria-live="polite"></span></div>
""" + PICTURE_ROW + """</section>
"""

PRINT_VIEW_SCRIPT = """  var moonrakerText = {
    "not-asked-yet": "The printer has not been asked yet.",
    "refused": "The printer refused to say how the print is going: its Moonraker does not "
      + "trust this service.",
    "error": "The printer answered with an error when asked how the print is going.",
    "unreachable": "The printer's Moonraker does not answer, so no print is followed.",
    "klipper-not-ready": "Klipper is not ready, so there is no print to follow."
  };
  var missedText = {
    "layer-unseen": "a layer came and went between two looks",
    "park-unseen": "the head parked and came back between two looks",
    "no-box": "no box was found",
    "no-answer": "the box did not answer",
    "no-output": "the box has no output",
    "nothing-chosen": "every output was switched off"
  };
  var endedText = {
    "complete": "complete",
    "cancelled": "cancelled",
    "error": "failed",
    "interrupted": "stopped without the printer saying how, as after a Klipper restart",
    "ended-unseen": "the next print started before its end was seen",
    "service-restarted": "the service restarted while following it"
  };
  function readingText(status) {
    var said = moonrakerText[status.moonraker] || status.moonraker;
    return status.detail ? said + " (" + status.detail + ")" : said;
  }
  function layerText(now) {
    if (now.current_layer === null) {
      return " The printer has not said which layer it is on yet. If it never does, the slicer "
        + "is not sending SET_PRINT_STATS_INFO, and no layer can be shot.";
    }
    var total = now.total_layer === null ? "" : " of " + now.total_layer;
    return " Layer " + now.current_layer + total + ".";
  }
  function printStateText(status) {
    var now = status.print;
    if (!now) { return readingText(status); }
    if (now.state === "paused") { return "Paused: " + now.filename + "." + layerText(now); }
    if (now.state !== "printing") {
      return "No print running (the printer says " + (now.state || "nothing") + ").";
    }
    return "Printing " + now.filename + "." + layerText(now);
  }
  function reasonText(reason) {
    if (missedText[reason]) { return missedText[reason]; }
    if (reason.indexOf("=") < 0) { return reason; }
    return reason.split(" ").map(function (pair) {
      var output = pair.split("=");
      return outputLabel(output[0]) + ": " + outputResultWords(output[1], output[0]);
    }).join(", ");
  }
  function missedSummary(missed) {
    var reasons = Object.keys(missed);
    if (reasons.length === 0) { return ""; }
    return " Missed " + missedCount(missed) + ": " + reasons.map(function (reason) {
      return reasonText(reason) + " (" + missed[reason] + ")";
    }).join("; ") + ".";
  }
  function missedCount(missed) {
    return Object.keys(missed).reduce(function (total, reason) {
      return total + missed[reason];
    }, 0);
  }
  function layerShare(now) {
    if (!now || now.current_layer === null || !now.total_layer) { return 0; }
    return Math.min(100, Math.round(100 * now.current_layer / now.total_layer));
  }
  function newestFollowed(status) {
    var newest = (status.prints || [])[0] || null;
    if (newest && newest.ended && newest.started_at < (status.print_card_cleared_at || 0)) {
      return null;
    }
    return newest;
  }
  function nowHintText(followed, status) {
    if (!followed && status.print_card_cleared_at && (status.prints || []).length) {
      return "Cleared. The last print is still under Recent prints.";
    }
    if (!followed) { return "No print followed yet. Sent means an output did its part."; }
    if (!followed.ended) {
      return "Counts of the print being followed. Sent means an output did its part.";
    }
    return "Counts of the last print, " + followed.filename + ", which ended "
      + (endedText[followed.ended] || followed.ended) + ". Sent means an output did its part.";
  }
  function showNow(status) {
    var followed = newestFollowed(status);
    var isOver = Boolean(followed && followed.ended) && !isUnderway(status.print);
    setText("now-title", isOver ? "Last print" : "Now printing");
    setText("now-hint", nowHintText(followed, status));
    showClearButton(status, Boolean(followed && followed.ended));
    document.getElementById("layer-bar").style.width = layerShare(status.print) + "%";
    setText("now-asked", followed ? followed.asked : 0);
    setText("now-sent", followed ? followed.confirmed : 0);
    setText("now-missed", followed ? missedCount(followed.missed) : 0);
    var why = followed
      ? (missedSummary(followed.missed) + partlyMissedSummary(followed.partly_missed)).trim()
      : "";
    showNowTallies(followed);
    var notice = document.getElementById("now-missed-why");
    notice.hidden = why === "";
    notice.textContent = why;
  }
  function showNowTallies(followed) {
    var tallies = followed ? outputTallies(followed.by_output) : [];
    var row = document.getElementById("now-tallies");
    row.hidden = tallies.length === 0;
    row.replaceChildren.apply(row, tallies);
  }
  function showClearButton(status, printIsOver) {
    var kept = keptSinceCleared(status);
    var anythingToClear = printIsOver || Boolean(kept.thumbnail || kept.picture);
    document.getElementById("clear-row").hidden = isUnderway(status.print) || !anythingToClear;
  }
  function clearPrintCard() {
    var button = document.getElementById("clear-print-card");
    button.disabled = true;
    setText("clear-result", "Clearing...");
    fetch("./print-card/clear", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function () {
        setText("clear-result", "");
        closeWholePicture();
        refresh();
      })
      .catch(function (problem) { setText("clear-result", problem.message); })
      .finally(function () { button.disabled = false; });
  }
  function startClearing() {
    document.getElementById("clear-print-card").addEventListener("click", clearPrintCard);
  }
  var builtinNowSaid = {
    "every-frame": "parked for every one of its frames",
    "picture-layers": "its frames parked only on the layers parked for a picture",
    "in-place": "its frames taken where the head is"
  };
  function builtinNowText(status, builtin) {
    if (!builtin.recording || !isUnderway(status.print)) { return ""; }
    if (!savedSettings.park_for_shots || !builtin.macro_takes_its_frames) {
      return "The printer's own timelapse is recording this print too.";
    }
    return "The printer's own timelapse is recording this print too, "
      + builtinNowSaid[builtinChoiceFollowed(builtin)] + ".";
  }
  function showBuiltinTimelapse(status) {
    var builtin = status.builtin_timelapse;
    var hasOne = Boolean(builtin) && builtin.recording !== null;
    var said = hasOne ? builtinNowText(status, builtin) : "";
    document.getElementById("builtin-videos").hidden = !hasOne;
    document.getElementById("now-builtin").hidden = said === "";
    setText("now-builtin", said);
  }
  function showPrint(status) {
    setText("print-state", printStateText(status));
    showNow(status);
    showBuiltinTimelapse(status);
    listPrints(status.prints || []);
    setText("record-problem", status.record_problem
      ? "This record could not be saved, so a restart will lose it: " + status.record_problem
      : "");
  }
"""
