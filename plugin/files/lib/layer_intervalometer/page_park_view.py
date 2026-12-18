# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Parked shots on the page: the plan card's rows, and the line saying how parking is going.

The rows sit in the plan card and save with it (`page_settings_view.py` lists their settings). The
line under the switch reads `parking` from `./status` (`parked_shots.py`): whether the macro is on
the printer, a park armed now, how many parks were made, and why the last picture was taken
without parking. The script part is function declarations only, inside the page script's scope.

Since 0.3.0 a second line says what parking does for the printer's own built-in timelapse, read
from `builtin_timelapse` in `./status`: shown only on a printer that has one (a Snapmaker U1),
since nowhere else does the park macro take its frames. Since 0.5.0 the wait before that frame
is a field of its own, shown with that line (`builtin_settle_s`).

Since 0.6.3 a choice of which of those frames are parked sits with them (`builtin_frames`, his call
of 2026-12-13): every frame, only the frames on a layer parked for a picture, or none. The line
says what the choice in force does, and asks for park 0.3.4 when the macro cannot keep every
frame in place (`parked_shots.py` then parks the frames on picture layers).

Since 0.9.0 a choice of where the head goes after the picture sits under the lift and the wait
(`park_way_back`, his call of 2026-12-18): straight on, the default, or back to the print. A line
under it says when the choice is not followed: the macro is older than park 0.4.0, or the spot is
too close to an edge for the slicer's lift (`park_way_back.py`).
"""

from __future__ import annotations

import json
from string import Template

from layer_intervalometer.park_macro import END_LINE

SLICER_LINE = "LI_PARK_SHOT LAYER={layer_num}"
# The stock line of Snapmaker's profile, in "Before layer change G-code", that the park macro
# replaces since park 0.3.0 (DESIGN.md 4.10).
STOCK_FRAME_LINE = "TIMELAPSE_TAKE_FRAME"
# What a park for the built-in timelapse costs, as the page says it: a few seconds a layer.
BUILTIN_PARK_COST = (
    "Each park adds a few seconds to the print: at about 4.5 seconds a layer, 300 layers add "
    "about 23 minutes."
)

PARK_ROWS = f"""  <p><label><input id="park-for-shots" type="checkbox"> Move the head out of the way
    for each picture</label></p>
  <div id="park-rows" hidden>
    <p id="park-state" class="hint"></p>
    <p id="builtin-park-state" class="hint" hidden></p>
    <p id="builtin-frames-row" hidden><label>For the printer's own timelapse, park
      <select id="builtin-frames">
        <option value="every-frame">for every frame, all at the same spot</option>
        <option value="picture-layers">only on the layers parked for a picture</option>
        <option value="in-place">never: its frames are taken where the head is</option>
      </select></label></p>
    <p><label>Park at X <input id="park-x" type="number" min="-1" max="2000" step="0.1"></label>
      <label>Y <input id="park-y" type="number" min="-1" max="2000" step="0.1"></label>
      <span class="hint">(-1 for the back of the bed)</span></p>
    <p><label>Lift the head <input id="park-lift-mm" type="number" min="0" max="20" step="0.5">
      mm</label> <label>and wait <input id="park-dwell-s" type="number" min="0.5" max="10"
      step="0.1"> seconds there for the picture</label></p>
    <p><label>After the picture, the head
      <select id="park-way-back">
        <option value="straight-on">goes straight on, to where the slicer takes it next</option>
        <option value="back-to-the-print">goes back to the print first</option>
      </select></label> <span class="hint">(straight on, it does not cross the print on its way
      to a prime tower behind it, so ooze lands on the tower; back to the print is for a slicer
      that prints again right after the Timelapse G-code, without a travel first)</span></p>
    <p id="park-way-back-state" class="hint" hidden></p>
    <p id="builtin-settle-row" hidden><label>For the printer's own timelapse, wait
      <input id="builtin-settle-s" type="number" min="1.5" max="10" step="0.1"> seconds at the
      park before its frame</label> <span class="hint">(1.5 at least: the printer's camera
      shows the head as it was up to a second before; a change counts from the next
      print)</span></p>
    <p class="hint">Needs the layer-intervalometer-park package on the printer, and this line in
      the slicer's Timelapse G-code, once per printer profile: <code>{SLICER_LINE}</code>. For
      the last picture, of the finished part, to be parked too, before the printer moves away
      at the end, also put <code>{END_LINE}</code> at the very top of the End G-code. The first
      picture, of the empty bed, is not parked. Keep the slicer's print sequence "by layer":
      "by object" is not tested and not supported for now.</p>
  </div>
"""

PARK_VIEW_SCRIPT_TEMPLATE = Template("""  function showParkRows() {
    document.getElementById("park-rows").hidden = !fieldOf("park_for_shots").checked;
  }
  function parkingText(parking) {
    if (!parking.macro_installed) {
      return "The park macro is not on this printer: install the layer-intervalometer-park " +
        "package first. Until then pictures are taken where the head is.";
    }
    if (!parking.macro_arms_itself) {
      return "The park macro is older than 0.1.0: update layer-intervalometer-park, or the " +
        "shortest layers can pass without their picture.";
    }
    if (parking.problem) {
      return "The last picture was taken without parking: " + parking.problem;
    }
    if (parking.armed_for_layer !== null) {
      return "Ready to park at the end of layer " + parking.armed_for_layer + ".";
    }
    if (parking.parks > 0) {
      return "Parked " + parking.parks + " times since the service started.";
    }
    return "The park macro is on this printer.";
  }
  function wayBackText(parking) {
    if (!parking.macro_installed || savedSettings.park_way_back === "back-to-the-print") {
      return "";
    }
    if (!parking.can_go_straight_on) {
      return "To go straight on after a park, update layer-intervalometer-park to 0.4.0 or " +
        "newer: until then the head goes back to the print first.";
    }
    if (parking.way_back_held_because) {
      return "Not straight on: " + parking.way_back_held_because + ".";
    }
    return "";
  }
  var builtinFramesSaid = {
    "every-frame": "the head parks at every layer for its frames, so they are all taken at the " +
      "same spot. " + $builtin_park_cost,
    "picture-layers": "its frames are taken at the spot on the layers parked for a picture, " +
      "and where the head is on the other layers.",
    "in-place": "its frames are all taken where the head is, as without this plugin."
  };
  function builtinChoice() {
    return savedSettings.builtin_frames || "every-frame";
  }
  function builtinChoiceFollowed(builtin) {
    var chosen = builtinChoice();
    if (chosen === "in-place" && !builtin.can_keep_frames_in_place) { return "picture-layers"; }
    return chosen;
  }
  function builtinUpdateText(builtin) {
    if (builtinChoiceFollowed(builtin) === builtinChoice()) { return ""; }
    return " To keep every frame where the head is, update layer-intervalometer-park to 0.3.4 " +
      "or newer: until then the frames on picture layers are parked.";
  }
  function builtinParkingText(builtin) {
    if (!builtin.macro_takes_its_frames) {
      return "This printer has its own timelapse. Install or update layer-intervalometer-park " +
        "to 0.3.2 or newer for its frames to be taken parked too.";
    }
    var said = builtinFramesSaid[builtinChoiceFollowed(builtin)] + builtinUpdateText(builtin);
    if (builtin.recording) {
      return "The printer's own timelapse is recording this print: " + said + " Take " +
        $stock_frame_line + " out of the slicer's Before layer change G-code: the park macro " +
        "takes that frame now.";
    }
    return "When the printer's own timelapse is on for a print, " + said;
  }
  function showParking(status) {
    setText("park-state", status.parking ? parkingText(status.parking) : "");
    var wayBack = status.parking ? wayBackText(status.parking) : "";
    document.getElementById("park-way-back-state").hidden = wayBack === "";
    setText("park-way-back-state", wayBack);
    var builtin = status.builtin_timelapse;
    var hasOne = Boolean(builtin) && builtin.recording !== null;
    document.getElementById("builtin-park-state").hidden = !hasOne;
    document.getElementById("builtin-frames-row").hidden = !hasOne;
    document.getElementById("builtin-settle-row").hidden =
      !hasOne || builtinChoiceFollowed(builtin) === "in-place";
    setText("builtin-park-state", hasOne ? builtinParkingText(builtin) : "");
  }
""")
PARK_VIEW_SCRIPT = PARK_VIEW_SCRIPT_TEMPLATE.substitute(
    builtin_park_cost=json.dumps(BUILTIN_PARK_COST), stock_frame_line=json.dumps(STOCK_FRAME_LINE)
)
