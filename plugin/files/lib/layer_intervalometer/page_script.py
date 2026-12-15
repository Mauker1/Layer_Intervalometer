# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's script: it reads `./status` every few seconds, posts `./test-shot` on a press, and
keeps the header's sentence and pill in step with what it read.

Each card's part is placed inside this script's scope so they share its helpers: what the box's
answers read as (`page_box_texts.py`), the print and the last prints (`page_print_view.py`,
`page_prints_view.py`), the box (`page_box_view.py`, its Bluetooth `page_radio_view.py`, its
faults `page_faults_view.py`, its outputs `page_outputs_view.py` and their infrared codes
`page_code_order_view.py`), the
settings (`page_settings_view.py`, `page_settings_saving.py`), the timer (`page_timer_view.py`),
parked shots (`page_park_view.py`), a video's length (`page_video_view.py`), the webcam
(`page_webcam_view.py`, a UniFi Protect camera `page_protect_view.py`), Make the video
(`page_video_handoff_view.py`) and a folder seen on the page (`page_webcam_folder_view.py`), the
"Next step"
card (`page_next_step_view.py`), the links into the guides (`page_guide_links.py`) and the test
shot (`page_test_shot_view.py`).

Everything it fetches is written into the page as text, never as markup: a serial device's name is
whatever its maker chose, and neither it nor anything a box answers gets to add to the page.

The test shot is `page_test_shot_view.py`; the folded cards are `page_folds.py`.
"""

from __future__ import annotations

from string import Template

from layer_intervalometer.page_box_texts import BOX_TEXTS_SCRIPT
from layer_intervalometer.page_box_view import BOX_VIEW_SCRIPT
from layer_intervalometer.page_code_order_view import CODE_ORDER_SCRIPT
from layer_intervalometer.page_faults_view import FAULTS_VIEW_SCRIPT
from layer_intervalometer.page_folds import folds_script
from layer_intervalometer.page_guide_links import GUIDE_LINKS_SCRIPT
from layer_intervalometer.page_next_step_view import NEXT_STEP_SCRIPT
from layer_intervalometer.page_outputs_view import OUTPUTS_VIEW_SCRIPT
from layer_intervalometer.page_park_view import PARK_VIEW_SCRIPT
from layer_intervalometer.page_picture_view import PICTURE_VIEW_SCRIPT
from layer_intervalometer.page_print_view import PRINT_VIEW_SCRIPT
from layer_intervalometer.page_prints_view import PRINTS_VIEW_SCRIPT
from layer_intervalometer.page_protect_view import PROTECT_VIEW_SCRIPT
from layer_intervalometer.page_radio_view import RADIO_VIEW_SCRIPT
from layer_intervalometer.page_settings_saving import SETTINGS_SAVING_SCRIPT
from layer_intervalometer.page_settings_view import SETTINGS_VIEW_SCRIPT
from layer_intervalometer.page_test_shot_view import TEST_SHOT_VIEW_SCRIPT
from layer_intervalometer.page_timer_view import TIMER_VIEW_SCRIPT
from layer_intervalometer.page_video_handoff_view import video_handoff_script
from layer_intervalometer.page_video_view import VIDEO_VIEW_SCRIPT
from layer_intervalometer.page_webcam_folder_view import WEBCAM_FOLDER_VIEW_SCRIPT
from layer_intervalometer.page_webcam_view import WEBCAM_VIEW_SCRIPT

STATUS_REFRESH_MS = 5000

SCRIPT_TEMPLATE = Template("""(function () {
$box_texts  var boxIsFound = false;
  var shotInFlight = false;
  var lastStatus = null;
  var shotButton = document.getElementById("test-shot");
  function setText(elementId, text) {
    document.getElementById(elementId).textContent = text;
  }
  function listItems(listId, texts) {
    var list = document.getElementById(listId);
    list.replaceChildren();
    texts.forEach(function (text) {
      var item = document.createElement("li");
      item.textContent = text;
      list.appendChild(item);
    });
  }
$print_view$prints_view$box_view$radio_view$faults_view$settings_view$code_order$outputs_view$park_view$video_view\
$settings_saving$timer_view$picture_view$webcam_view$protect_view$video_handoff$webcam_folder_view\
$next_step$guide_links$test_shot_view$folds\
  function settleShotButton() {
    shotButton.disabled = !boxIsFound || shotInFlight;
  }
  function isUnderway(now) {
    return Boolean(now) && (now.state === "printing" || now.state === "paused");
  }
  function stateLineText(status) {
    if (status.box.state !== "found") { return stateText[status.box.state] || status.box.state; }
    if (isUnderway(status.print)) { return printStateText(status); }
    if (picturesAreOn()) { return "Ready. Pictures are taken during prints."; }
    return "Ready. Pictures are off: switch them on to shoot the next print.";
  }
  function pillOf(status) {
    if (status.box.state !== "found") { return ["warn", "No box"]; }
    if (!picturesAreOn()) { return ["idle", "Pictures off"]; }
    if (isUnderway(status.print)) { return ["ok", "Taking pictures"]; }
    return ["ok", "Ready"];
  }
  function showHeader(status) {
    setText("state-line", stateLineText(status));
    var pill = pillOf(status);
    var element = document.getElementById("pictures-pill");
    element.className = "pill " + pill[0];
    element.textContent = pill[1];
  }
  function showHeaderAgain() {
    if (lastStatus) { showHeader(lastStatus); showNext(lastStatus); }
  }
  function show(status) {
    lastStatus = status;
    boxIsFound = status.box.state === "found";
    settleShotButton();
    showBox(status);
    showOutputs(status);
    showPrint(status);
    showParking(status);
    showVideoPlan(status);
    if (status.timer) { showTimer(status.timer); }
    showLatestPicture(status);
    showWebcam(status);
    showNext(status);
    showHeader(status);
  }
  function refusedText(response) {
    if (response.status === 401 || response.status === 403) {
      return "Not authorised. Log in to the printer's web interface, then reload this page.";
    }
    return "The service answered " + response.status + ".";
  }
  function jsonOf(response) {
    var declared = response.headers.get("Content-Type") || "";
    if (declared.indexOf("application/json") !== 0) { throw new Error(refusedText(response)); }
    return response.json();
  }
  function refresh() {
    fetch("./status", { cache: "no-store", credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) { throw new Error(refusedText(response)); }
        return response.json();
      })
      .then(show)
      .catch(function (problem) {
        boxIsFound = false;
        settleShotButton();
        setText("state-line", problem.message);
      });
  }
  shotButton.addEventListener("click", fireTestShot);
  loadSettings();
  startFaults();
  startPicture();
  startClearing();
  startFaultLines();
  startWebcam();
  startProtect();
  startVideoHandoff();
  startWebcamFolderView();
  refresh();
  setInterval(refresh, $refresh_ms);
})();
""")


def page_script() -> str:
    """The script as the page carries it."""
    return SCRIPT_TEMPLATE.substitute(
        refresh_ms=STATUS_REFRESH_MS,
        box_texts=BOX_TEXTS_SCRIPT,
        print_view=PRINT_VIEW_SCRIPT,
        prints_view=PRINTS_VIEW_SCRIPT,
        box_view=BOX_VIEW_SCRIPT,
        radio_view=RADIO_VIEW_SCRIPT,
        faults_view=FAULTS_VIEW_SCRIPT,
        settings_view=SETTINGS_VIEW_SCRIPT,
        code_order=CODE_ORDER_SCRIPT,
        outputs_view=OUTPUTS_VIEW_SCRIPT,
        park_view=PARK_VIEW_SCRIPT,
        video_view=VIDEO_VIEW_SCRIPT,
        settings_saving=SETTINGS_SAVING_SCRIPT,
        timer_view=TIMER_VIEW_SCRIPT,
        picture_view=PICTURE_VIEW_SCRIPT,
        webcam_view=WEBCAM_VIEW_SCRIPT,
        protect_view=PROTECT_VIEW_SCRIPT,
        video_handoff=video_handoff_script(),
        webcam_folder_view=WEBCAM_FOLDER_VIEW_SCRIPT,
        next_step=NEXT_STEP_SCRIPT,
        guide_links=GUIDE_LINKS_SCRIPT,
        folds=folds_script(),
        test_shot_view=TEST_SHOT_VIEW_SCRIPT,
    )
