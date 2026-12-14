# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Links into the guides (`page_guide_view.py`), and the guides' one button.

A link opens the guides card and its section, then scrolls to it. "Go through setup again"
clears the camera's confirmation, so the "Next step" card asks for a test shot and an answer
again, and scrolls up to that card (his ask, 2026-11-29). Links are made as elements with
their text set, never as markup.

Function declarations only, placed inside the page script's own scope.
"""

from __future__ import annotations

GUIDE_LINKS_SCRIPT = """  var GUIDE_TITLES = {
    "first-setup": "First setup", "cable": "Shutter cable", "infrared": "Infrared",
    "servo": "Servo", "phone": "Phone over Bluetooth", "layer-numbers": "Layer numbers",
    "before-each-print": "Before each print", "missed-shots": "When shots are missed",
    "usb": "Camera on USB", "webcam": "Webcam", "parking": "Parked pictures",
    "builtin-timelapse": "The U1's own timelapse"
  };
  var OUTPUT_GUIDES = {
    "bluetooth": "phone", "cable": "cable", "infrared": "infrared", "servo": "servo",
    "usb": "usb", "webcam": "webcam"
  };
  function openGuide(name) {
    var section = document.getElementById("guide-" + name);
    document.getElementById("guides").open = true;
    section.open = true;
    section.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function guideLink(name, text) {
    var link = document.createElement("a");
    link.href = "#guide-" + name;
    link.textContent = text || GUIDE_TITLES[name];
    link.addEventListener("click", function (event) {
      event.preventDefault();
      openGuide(name);
    });
    return link;
  }
  function showGuideLinks(listId, names) {
    var list = document.getElementById(listId);
    list.replaceChildren.apply(list, names.map(function (name) { return guideLink(name); }));
  }
  document.getElementById("setup-again").addEventListener("click", function () {
    postSettings({ camera_confirmed_on_port: "" })
      .then(function (answer) {
        if (answer.error) { setText("setup-again-result", answer.error + "."); return; }
        rememberSaved(answer.settings, ACKNOWLEDGEMENTS);
        lastTestShot = null;
        tipsAreAsked = false;
        setText("setup-again-result", "Done: the Next step card asks for a test shot again.");
        showHeaderAgain();
        document.getElementById("next-card").scrollIntoView({ behavior: "smooth", block: "start" });
      })
      .catch(function (problem) { setText("setup-again-result", problem.message); });
  });
"""
