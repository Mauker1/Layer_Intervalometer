# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's settings: the plan card, the header's Take pictures switch, and the script that
reads and saves them.

The fields are plain inputs with no form around them, so nothing can be submitted by the browser
on its own: the only way a change reaches the service is the script's POST to `./settings`, as
`application/json`, which a page on another site cannot send. The service checks every value and
answers with the settings in force, or with why it refused; the page shows whichever it got.

Any subset of the settings may be posted, so each part saves only its own: the switch posts
Take pictures alone the moment it is flipped (his call, 2026-11-29), the plan card its own fields,
and the timer card (`page_timer_view.py`) the timer's. A save fills back only the fields it
posted, so a change waiting in another card is never overwritten.

Each field's id is the setting's name with dashes, so one table (`SETTING_FIELDS`) reads them all.
A "list" field (0.0.20, the box card's outputs) is a container read and filled by
`page_outputs_view.py`.
Saving is `page_settings_saving.py`. The script part is function declarations only, placed inside
the page script's own scope.
"""

from __future__ import annotations

from layer_intervalometer.page_park_view import PARK_ROWS
from layer_intervalometer.page_video_view import VIDEO_MODE_OPTION, VIDEO_ROW

PLAN_CARD = """<section class="card plan">
  <h2>Plan</h2>
  <p id="plan-sentence" class="sentence"></p>
  <p><label>During a print, take <select id="shot-mode">
    <option value="per-layer">a picture every few layers</option>
    <option value="time">a picture every few seconds</option>
""" + VIDEO_MODE_OPTION + """  </select></label></p>
  <p id="by-layers-row"><label>A picture every <input id="every-n-layers" type="number" min="1"
    max="1000" step="1"> layers</label></p>
  <p id="by-time-row" hidden><label>A picture every <input id="print-interval-s" type="number"
    min="1" max="3600" step="1"> seconds</label> <span id="print-estimate" class="hint"></span></p>
""" + VIDEO_ROW + """
  <p><label><input id="frame-at-print-end" type="checkbox"> One more picture when the print is
    over, however it ended</label></p>
""" + PARK_ROWS + """  <details class="more"><summary>More settings</summary>
    <p><label>Never two pictures closer than <input id="minimum-gap-s" type="number" min="0"
      max="60" step="0.5"> seconds</label></p>
    <p class="hint">A picture due sooner waits until the gap has passed, then fires. The test
      shot and the timer keep the gap too.</p>
    <p class="hint">With more than one layer between pictures, a picture is taken whenever a new
      block of layers begins. By time, the clock starts at layer 1 and stops while the print is
      paused; if the printer never says which layer it is on, it starts with the print.</p>
  </details>
  <div class="buttons"><button id="save-settings" class="btn primary" type="button" disabled>Save
    the plan</button>
  <span id="settings-result" class="hint" aria-live="polite"></span></div>
</section>
"""

SETTINGS_VIEW_SCRIPT = """  var picturesSwitch = document.getElementById("take-pictures");
  var SETTING_FIELDS = {
    take_pictures: "checkbox", shot_mode: "text", every_n_layers: "number",
    print_interval_s: "number", frame_at_print_end: "checkbox", minimum_gap_s: "number",
    video_length_s: "number", video_fps: "number",
    timer_interval_s: "number", timer_stop_after_h: "number", timer_during_a_print: "text",
    park_for_shots: "checkbox", park_x: "number", park_y: "number", park_lift_mm: "number",
    park_dwell_s: "number", park_way_back: "text", builtin_settle_s: "number",
    builtin_frames: "text",
    outputs_off: "list", outputs_on: "list", infrared_codes: "list",
    webcam_snapshot_url: "text", network_camera_kind: "text", network_camera_address: "text",
    network_camera_id: "text", network_camera_own_certificate: "checkbox"
  };
  var PLAN_SETTINGS = [
    "shot_mode", "every_n_layers", "print_interval_s", "frame_at_print_end", "minimum_gap_s",
    "video_length_s", "video_fps",
    "park_for_shots", "park_x", "park_y", "park_lift_mm", "park_dwell_s", "park_way_back",
    "builtin_settle_s", "builtin_frames"
  ];
  var TIMER_SETTINGS = ["timer_interval_s", "timer_stop_after_h", "timer_during_a_print"];
  function fieldOf(settingName) {
    return document.getElementById(settingName.replace(/_/g, "-"));
  }
  function picturesAreOn() {
    return picturesSwitch.checked;
  }
  function keptText(answer) {
    if (answer.problem) { return "In force, but not saved: " + answer.problem; }
    if (!answer.kept_in_a_file) { return "In force until the service restarts."; }
    return "";
  }
  function estimateText(intervalField) {
    var interval = Math.max(Number(intervalField.value), Number(fieldOf("minimum_gap_s").value));
    if (!(interval > 0)) { return ""; }
    return "(about " + Math.round(3600 / interval) + " pictures an hour)";
  }
  function everyText() {
    if (fieldOf("shot_mode").value === "video-length") { return videoEveryText(); }
    if (fieldOf("shot_mode").value === "time") {
      return "A picture every " + fieldOf("print_interval_s").value + " seconds";
    }
    var layers = Number(fieldOf("every_n_layers").value);
    return layers === 1 ? "A picture every layer" : "A picture every " + layers + " layers";
  }
  function showPlan() {
    var mode = fieldOf("shot_mode").value;
    document.getElementById("by-layers-row").hidden = mode !== "per-layer";
    document.getElementById("by-time-row").hidden = mode !== "time";
    document.getElementById("by-video-row").hidden = mode !== "video-length";
    showVideoPlan(lastStatus);
    var ending = fieldOf("frame_at_print_end").checked ? ", and one of the finished print." : ".";
    var parked = fieldOf("park_for_shots").checked ? " with the head moved out of the way" : "";
    setText("plan-sentence", everyText() + parked + ", the empty bed first" + ending);
    showParkRows();
    setText("print-estimate", estimateText(fieldOf("print_interval_s")));
    setText("timer-estimate", estimateText(fieldOf("timer_interval_s")));
  }
  function fillFields(settings, names) {
    rememberSaved(settings, names);
    names.forEach(function (name) {
      var field = fieldOf(name);
      if (SETTING_FIELDS[name] === "checkbox") { field.checked = settings[name]; }
      else if (SETTING_FIELDS[name] === "list") { fillList(name, settings[name]); }
      else { field.value = settings[name]; }
    });
    showPlan();
  }
  function loadSettings() {
    fetch("./settings", { cache: "no-store", credentials: "same-origin" })
      .then(jsonOf)
      .then(function (answer) {
        fillFields(answer.settings, Object.keys(SETTING_FIELDS));
        rememberSaved(answer.settings, ACKNOWLEDGEMENTS);
        settingsAreRead = true;
        var buttons = ["save-settings", "save-timer-settings", "save-outputs", "take-pictures"];
        buttons.forEach(function (id) { document.getElementById(id).disabled = false; });
        setText("settings-result", keptText(answer));
        showHeaderAgain();
        showUnsaved();
      })
      .catch(function (problem) { setText("settings-result", problem.message); });
  }
"""
