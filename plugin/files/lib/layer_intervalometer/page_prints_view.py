# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's card of the last few prints: one line each, with its shots counted and how it ended.
Since 0.4.0 also each output's own count under the line, "servo 15 of 15", box outputs first and
the camera on USB last, and the shots one output missed while another fired (his calls and the
mockup of 2026-12-09). Since 0.4.2 the print card shows the newest print's counts per output too,
through the same `outputTallies`.

Function declarations only, placed inside the page script's own scope after the print view, whose
`showPrint` calls `listPrints`. Written as text, never markup.
"""

from __future__ import annotations

from layer_intervalometer.page_webcam_view import WEBCAM_PICTURES_PART

# Where the video tool is published (`video-tool/` in this repository, since 0.0.28). It is linked
# rather than served from the printer: browsers make videos only on an https page or on the
# computer's own, and this page is plain http on the printer's address, where the tool would have
# no encoder (measured in Chrome, 2026-12-05). A link loads nothing, so the page still works on a
# printer with no internet; the tool needs it only once, to open.
VIDEO_TOOL_ADDRESS = "https://mauker.com.br/tools/timelapse-video-maker/"

PRINTS_CARD = f"""<details class="card fold prints">
  <summary><h2>Recent prints</h2></summary>
  <ul id="prints" class="rows"></ul>
  <p id="record-problem" class="hint"></p>
{WEBCAM_PICTURES_PART}  <p class="hint">Pictures copied off the camera? <a id="video-tool-link"
    href="{VIDEO_TOOL_ADDRESS}" target="_blank" rel="noopener">Make the video</a> on your own
    computer, with nothing uploaded.</p>
</details>
"""

PRINTS_VIEW_SCRIPT = """  function offSummary(picturesOff) {
    if (!picturesOff) { return ""; }
    return " " + picturesOff + " due while pictures were off.";
  }
  function printLine(followed) {
    var started = new Date(followed.started_at * 1000).toLocaleString();
    var ended = followed.ended
      ? " Ended: " + (endedText[followed.ended] || followed.ended) + "."
      : " Still being followed.";
    return followed.filename + ", started " + started + ". "
      + followed.asked + " shots asked, " + followed.confirmed + " sent."
      + missedSummary(followed.missed) + partlyMissedSummary(followed.partly_missed)
      + offSummary(followed.pictures_off) + ended;
  }
  function partlyMissedSummary(partlyMissed) {
    var reasons = Object.keys(partlyMissed || {});
    if (reasons.length === 0) { return ""; }
    return " Missed by one output: " + reasons.map(function (reason) {
      return reasonText(reason) + " (" + partlyMissed[reason] + ")";
    }).join("; ") + ".";
  }
  function outputsInOrder(byOutput) {
    var outputs = Object.keys(byOutput || {});
    var last = ["usb", "webcam"];
    return outputs.filter(function (output) { return last.indexOf(output) < 0; })
      .concat(last.filter(function (output) { return outputs.indexOf(output) >= 0; }));
  }
  function tallyOf(output, counts) {
    var tally = document.createElement("span");
    tally.className = "tally " + (counts.sent === counts.asked ? "ok" : "warn");
    tally.textContent = outputLabel(output) + " " + counts.sent + " of " + counts.asked;
    return tally;
  }
  function outputTallies(byOutput) {
    return outputsInOrder(byOutput).map(function (output) {
      return tallyOf(output, byOutput[output]);
    });
  }
  function printItem(followed) {
    var item = document.createElement("li");
    item.textContent = printLine(followed);
    var tallies = outputTallies(followed.by_output);
    if (tallies.length) {
      var row = document.createElement("div");
      row.className = "tallies";
      row.append.apply(row, tallies);
      item.appendChild(row);
    }
    return item;
  }
  function listPrints(prints) {
    if (!prints.length) {
      listItems("prints", ["No print followed yet."]);
      return;
    }
    var list = document.getElementById("prints");
    list.replaceChildren.apply(list, prints.map(printItem));
  }
"""
