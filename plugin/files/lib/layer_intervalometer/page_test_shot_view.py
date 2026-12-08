# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's test shot: the header's button posts `./test-shot` and says what the box answered.

The button is live only while a box is found, and only one shot is asked for at a time
(`settleShotButton` in `page_script.py`). The post carries `{}` as `application/json`, which is
what the service insists on. A shot the box answered is the one the "Next step" card asks
about, with its time and what each output answered.

Function declarations only, placed inside the page script's own scope.
"""

from __future__ import annotations

TEST_SHOT_VIEW_SCRIPT = """  function outputsText(outputs) {
    return Object.keys(outputs).map(function (output) {
      return outputLabel(output) + ": " + outputResultWords(outputs[output], output);
    }).join("; ");
  }
  function shotText(shot) {
    if (shot.error) { return "The service refused: " + shot.error + "."; }
    var parts = [shotOutcomeText[shot.outcome] || shot.outcome];
    if (shot.shot) { parts.push("Shot " + shot.shot + "."); }
    if (shot.outputs) { parts.push(outputsText(shot.outputs) + "."); }
    if (shot.detail) { parts.push(shot.detail); }
    return parts.join(" ");
  }
  function fireTestShot() {
    shotInFlight = true;
    settleShotButton();
    setText("test-shot-result", "Asking the box to fire...");
    fetch("./test-shot", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function (shot) {
        if (shot.outcome === "fired") {
          lastTestShot = { time: new Date().toLocaleTimeString(), outputs: shot.outputs || {} };
          tipsAreAsked = false;
          showHeaderAgain();
        }
        setText("test-shot-result", shotText(shot));
      })
      .catch(function (problem) { setText("test-shot-result", problem.message); })
      .finally(function () {
        shotInFlight = false;
        refresh();
      });
  }
"""
