# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's "Next step" card: the one thing standing between you and a print being shot, or
"Needs attention" when something went wrong since, and nothing at all when all is well (his
calls, 2026-11-29). The header already says "Ready" then, and the plan card takes the room.

It uses only what the page can see, and asks for the one thing it cannot: whether a camera
really took the test shot. It never assumes which camera, or how many: an output that answers
"no phone connected" holds nothing up, since a shot counts once any way of firing sent it. The
answer is kept with the settings (`camera_confirmed_on_port`), for the box it was given on.

In order: a box whose program has stopped (unplug it and plug it back in); no box; no test shot
sent through any output since the page opened; no answer yet for this box; then, needing
attention, a print by layer that has said no layer after ten minutes, and the newest print's
missed shots until they are acknowledged (`misses_acknowledged_for`).
Take pictures being off is not here: it is a choice, and the header says it.

Function declarations only, placed inside the page script's own scope.
"""

from __future__ import annotations

NEXT_CARD = """<section id="next-card" class="card next" hidden>
  <h2 id="next-title">Next step</h2>
  <p id="next-text" class="sentence"></p>
  <div id="next-confirm" class="buttons" hidden>
    <button id="next-yes" class="btn primary" type="button">Yes, it did</button>
    <button id="next-no" class="btn" type="button">No</button>
  </div>
  <div id="next-tips" hidden>
    <p>Check the guide for each way the box fires, then press Test shot again:</p>
    <p id="next-tip-guides" class="links"></p>
  </div>
  <div id="next-acknowledge" class="buttons" hidden>
    <button id="next-ok" class="btn" type="button">OK, got it</button>
  </div>
  <p id="next-guides" class="links"></p>
  <p id="next-result" class="hint" aria-live="polite"></p>
</section>
"""

NEXT_STEP_SCRIPT = """  var ACKNOWLEDGEMENTS = [
    "camera_confirmed_on_port", "misses_acknowledged_for", "box_faults_cleared",
    "usb_camera_faults_cleared"
  ];
  var LAYERLESS_AFTER_S = 600;
  var settingsAreRead = false;
  var lastTestShot = null;
  var tipsAreAsked = false;
  var pendingAcknowledgement = 0;
  function anySent(outputs) {
    return Object.keys(outputs).some(function (output) { return outputs[output] === "ok"; });
  }
  function guidesOfMissed(missed) {
    var guides = [];
    Object.keys(missed).forEach(function (reason) {
      Object.keys(OUTPUT_GUIDES).forEach(function (output) {
        if (reason.indexOf(output + "=") >= 0) { guides.push(OUTPUT_GUIDES[output]); }
      });
    });
    return guides.length ? guides : ["missed-shots"];
  }
  function setupStep(box) {
    if (box.state === "box-at-prompt") {
      return { kind: "attention", guides: [],
        text: "The box's program has stopped. Unplug the box from the printer and plug it "
          + "back in; it starts again by itself." };
    }
    if (box.state !== "found") {
      return { kind: "next", guides: ["first-setup"],
        text: "Plug the box into the printer's USB." };
    }
    if (box.port && savedSettings.camera_confirmed_on_port === box.port) { return null; }
    if (!lastTestShot || !anySent(lastTestShot.outputs)) {
      return { kind: "next", text: "Press Test shot, then look at your camera.", guides: [] };
    }
    return { kind: "next", action: "confirm", guides: [],
      text: "Did your camera take the test shot? Sent at " + lastTestShot.time + ": "
        + outputsText(lastTestShot.outputs) + "." };
  }
  function layerlessStep(status) {
    var now = status.print;
    var newest = (status.prints || [])[0];
    if (!now || now.state !== "printing" || now.current_layer !== null) { return null; }
    if (savedSettings.shot_mode === "time" || !newest || newest.ended) { return null; }
    if (Date.now() / 1000 - newest.started_at < LAYERLESS_AFTER_S) { return null; }
    return { kind: "attention", guides: ["layer-numbers"],
      text: "This print has said no layer number in ten minutes, so no picture by layer is "
        + "taken." };
  }
  function missedShotsText(followed) {
    var count = missedCount(followed.missed);
    var reasons = Object.keys(followed.missed).map(function (reason) {
      return reasonText(reason) + " (" + followed.missed[reason] + ")";
    });
    return "The last print, " + followed.filename + ", missed " + count
      + (count === 1 ? " shot: " : " shots: ") + reasons.join("; ") + ".";
  }
  function missedStep(status) {
    var newest = (status.prints || [])[0];
    if (!newest || !newest.ended || isUnderway(status.print)) { return null; }
    if (!missedCount(newest.missed)) { return null; }
    if (newest.started_at === savedSettings.misses_acknowledged_for) { return null; }
    return { kind: "attention", action: "acknowledge", acknowledge: newest.started_at,
      guides: guidesOfMissed(newest.missed),
      text: missedShotsText(newest) };
  }
  function nextStep(status) {
    if (!settingsAreRead) { return null; }
    return setupStep(status.box) || layerlessStep(status) || missedStep(status);
  }
  function showNext(status) {
    var step = nextStep(status);
    document.getElementById("next-card").hidden = !step;
    if (!step) { return; }
    setText("next-title", step.kind === "attention" ? "Needs attention" : "Next step");
    setText("next-text", step.text);
    document.getElementById("next-confirm").hidden = step.action !== "confirm";
    document.getElementById("next-acknowledge").hidden = step.action !== "acknowledge";
    document.getElementById("next-tips").hidden = step.action !== "confirm" || !tipsAreAsked;
    showGuideLinks("next-tip-guides", (status.box.outputs || []).map(function (output) {
      return OUTPUT_GUIDES[output] || "first-setup";
    }));
    showGuideLinks("next-guides", step.guides);
    pendingAcknowledgement = step.acknowledge || 0;
  }
  function acknowledge(posted) {
    setText("next-result", "Saving...");
    postSettings(posted)
      .then(function (answer) {
        if (answer.error) { setText("next-result", "Not saved: " + answer.error + "."); return; }
        rememberSaved(answer.settings, ACKNOWLEDGEMENTS);
        setText("next-result", "");
        showHeaderAgain();
      })
      .catch(function (problem) { setText("next-result", problem.message); });
  }
  document.getElementById("next-yes").addEventListener("click", function () {
    acknowledge({ camera_confirmed_on_port: lastStatus.box.port });
  });
  document.getElementById("next-no").addEventListener("click", function () {
    tipsAreAsked = true;
    showHeaderAgain();
  });
  document.getElementById("next-ok").addEventListener("click", function () {
    acknowledge({ misses_acknowledged_for: pendingAcknowledgement });
  });
"""
