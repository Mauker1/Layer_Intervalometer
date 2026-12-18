# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Cheap assertions on the rendered page, standing in for a browser the gate does not have."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import layer_intervalometer
from layer_intervalometer.page_faults_view import FAULTS_VIEW_SCRIPT
from layer_intervalometer.page_park_view import BUILTIN_PARK_COST, STOCK_FRAME_LINE
from layer_intervalometer.page_prints_view import VIDEO_TOOL_ADDRESS
from layer_intervalometer.page_video_handoff_view import (
    HANDOFF_KINDS,
    OPENED_BY_PRINTER,
    video_tool_origin,
)
from layer_intervalometer.setting_checks import INFRARED_CODES, OUTPUT_KINDS
from layer_intervalometer.settings import IntervalometerSettings

# An attribute that makes the browser fetch or navigate, holding a path that starts at the site's
# root. Matched as a property of the page rather than as the string it happens to be today.
ABSOLUTE_PATH_PATTERN = re.compile(r"""(?:href|src|action)\s*=\s*["']/""")
ELEMENT_ID_PATTERN = re.compile(r'\bid="([^"]+)"')
# What the browser loads by itself: an element's src, or a <link> (a stylesheet, an icon). A plain
# link to another site loads nothing until it is followed, so it is not counted (0.0.28).
FETCHED_FROM_ELSEWHERE_PATTERN = re.compile(
    r"""(?:\bsrc|<link\b[^>]*\bhref)\s*=\s*["'](?:https?:)?//"""
)


# Kept with the settings since 0.0.12 but answered on the page, not typed into a field.
# Settings no field is for: what the page acknowledges, and when the print card was cleared.
ACKNOWLEDGEMENTS = {
    "camera_confirmed_on_port",
    "misses_acknowledged_for",
    "print_card_cleared_at",
    "box_faults_cleared",
    "usb_camera_faults_cleared",
}
GUIDE_TITLES_PATTERN = re.compile(r'"([a-z-]+)": "[A-Z][^"]+"')


def button_tag(page: str, button_id: str) -> str:
    """The opening tag of one button, whatever order its attributes come in."""
    found = re.search(rf'<button id="{button_id}"[^>]*>', page)
    assert found is not None, button_id
    return found.group(0)


def test_the_page_emits_no_absolute_path_of_its_own() -> None:
    # nginx publishes the plugin under a prefix the service is never told about. An absolute path
    # sends the reader to the printer's dashboard, and it tests perfectly against the service port.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert ABSOLUTE_PATH_PATTERN.search(page) is None


def test_the_page_states_the_version_it_was_given() -> None:
    assert "Version 9.8.7 " in layer_intervalometer.render_status_page("9.8.7")


def test_the_version_cannot_carry_markup_into_the_page() -> None:
    # The page carries a script of its own now, so the test looks where the version goes.
    page = layer_intervalometer.render_status_page("<script>")
    assert "Version <script>" not in page
    assert "Version &lt;script&gt; " in page


def test_the_page_says_plainly_what_it_does_and_that_it_starts_off() -> None:
    # Since 0.0.7 nothing fires during a print until Take pictures is switched on (your call,
    # 2026-11-25). Someone updating from 0.0.6 has to be able to read why it stopped.
    page = layer_intervalometer.render_status_page("0.0.0")
    for point in layer_intervalometer.WHAT_IT_DOES:
        assert f"<li>{html.escape(point)}</li>" in page
    points = layer_intervalometer.WHAT_IT_DOES
    assert any("Take pictures starts switched off." in point for point in points)


def test_the_page_has_a_field_for_every_setting() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    # One field per setting, its id the setting's name with dashes: the script reads them by that.
    for setting in set(IntervalometerSettings().as_report()) - ACKNOWLEDGEMENTS:
        field_id = setting.replace("_", "-")
        assert f'id="{field_id}"' in page, field_id


def test_the_timer_is_started_and_stopped_relatively_as_json() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'fetch("./timer/" + action' in page
    assert 'id="timer-start"' in page
    assert button_tag(page, "timer-stop").endswith(" disabled>")


def test_the_settings_are_read_and_posted_relatively_as_json_and_never_by_a_form() -> None:
    # No form element: nothing the browser could submit on its own, only the script's JSON post.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'fetch("./settings"' in page
    assert "body: JSON.stringify(posted)" in page
    assert "<form" not in page


def test_each_save_posts_only_its_own_settings() -> None:
    # 0.0.10: the plan and the timer save apart, so a change waiting in one card survives a save
    # of the other; the header switch posts Take pictures alone, the moment it is flipped.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "saveSettings(PLAN_SETTINGS, " in page
    assert "saveSettings(TIMER_SETTINGS, " in page
    assert "postSettings({ take_pictures: wanted })" in page
    assert 'picturesSwitch.addEventListener("change", switchPictures)' in page


def test_the_plan_and_the_timer_settings_together_are_every_setting_but_the_switch() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    named = set(re.findall(r'"([a-z_]+)"', page.split("var PLAN_SETTINGS = [")[1].split("];")[0]))
    named |= set(re.findall(r'"([a-z_]+)"', page.split("var TIMER_SETTINGS = [")[1].split("];")[0]))
    outputs_table = page.split("var OUTPUT_SETTINGS = [")[1].split("];")[0]
    named |= set(re.findall(r'"([a-z_]+)"', outputs_table))
    assert named == set(IntervalometerSettings().as_report()) - {"take_pictures"} - ACKNOWLEDGEMENTS


def test_the_save_buttons_and_the_switch_start_disabled_until_the_settings_are_read() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert button_tag(page, "save-settings").endswith(" disabled>")
    assert button_tag(page, "save-timer-settings").endswith(" disabled>")
    assert button_tag(page, "save-outputs").endswith(" disabled>")
    assert '<input id="take-pictures" type="checkbox" disabled>' in page


def test_the_page_has_a_place_for_the_print_and_its_shots() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'id="print-state"' in page
    assert 'id="prints"' in page
    assert "showPrint(status);" in page


def test_the_page_asks_for_the_status_relatively() -> None:
    assert 'fetch("./status"' in layer_intervalometer.render_status_page("0.0.0")


def test_what_the_page_fetches_is_written_as_text_never_as_markup() -> None:
    # A serial device's name is whatever its maker chose; it must not add anything to the page.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "innerHTML" not in page
    assert "insertAdjacentHTML" not in page
    assert "document.write" not in page


def test_the_test_shot_is_posted_relatively_as_json() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'fetch("./test-shot"' in page
    assert 'method: "POST"' in page
    assert '"Content-Type": "application/json"' in page


def test_the_test_shot_button_starts_disabled_until_a_box_is_found() -> None:
    # Enabled by the script from /status only; a page that has not heard from the service yet
    # offers nothing to press.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert button_tag(page, "test-shot").endswith(" disabled>")


def test_every_element_id_is_used_once() -> None:
    # The phone and the wide layouts are one page reflowed, never two copies: the script finds
    # each element by its id, and a second element with the same id would never be filled.
    ids = ELEMENT_ID_PATTERN.findall(layer_intervalometer.render_status_page("0.0.0"))
    assert len(ids) == len(set(ids))


def test_the_page_loads_nothing_from_anywhere_else() -> None:
    # The printer serves the page on a LAN that may have no internet: fonts and scripts are its own.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert FETCHED_FROM_ELSEWHERE_PATTERN.search(page) is None
    assert "@import" not in page


def test_the_guard_still_catches_a_script_or_a_stylesheet_from_elsewhere() -> None:
    # Narrowed in 0.0.28 to leave plain links alone; what it is for must still fail it.
    assert FETCHED_FROM_ELSEWHERE_PATTERN.search('<script src="https://cdn.example/x.js">')
    stylesheet_from_elsewhere = '<link rel="stylesheet" href="//cdn.example/x.css">'
    assert FETCHED_FROM_ELSEWHERE_PATTERN.search(stylesheet_from_elsewhere)
    assert FETCHED_FROM_ELSEWHERE_PATTERN.search('<a href="https://example.org/">') is None


def test_the_recent_prints_card_links_to_the_video_tool_in_a_new_tab() -> None:
    # 0.0.28: the tool cannot run from the printer's own http page, so the page links to where it
    # is published, and the printer's page stays open behind it.
    page = layer_intervalometer.render_status_page("0.0.0")
    link = re.search(r'<a id="video-tool-link"[^>]*>', page)
    assert link is not None
    assert f'href="{VIDEO_TOOL_ADDRESS}"' in link.group(0)
    assert 'target="_blank"' in link.group(0)
    assert 'rel="noopener"' in link.group(0)
    assert VIDEO_TOOL_ADDRESS.startswith("https://")


def test_the_page_has_a_phone_layout_and_folds_that_open_on_a_wide_screen() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in page
    assert "@media (max-width: 759px)" in page
    assert 'window.matchMedia("(min-width: 760px)")' in page
    assert page.count('class="card fold ') == 4


def test_the_infrared_lights_still_sending_answer_has_words() -> None:
    assert '"still-sending": ' in layer_intervalometer.render_status_page("0.0.0")


def test_a_box_whose_program_stopped_is_said_plainly_with_what_to_do() -> None:
    # On his U1 (2026-11-30) the bench XIAO stopped at its prompt overnight and the page said only
    # "A device answered, but not as a box." Unplugging it brought it back.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '"box-at-prompt": "The box\'s program has stopped' in page
    assert 'if (box.state === "box-at-prompt") {' in page
    assert "Unplug the box from the printer and plug it " in page


def test_a_box_whose_radio_did_not_start_says_the_other_outputs_still_fire() -> None:
    # Box firmware 0.5.1: on his U1 (2026-12-02) the radio would not start and the program ended,
    # taking the cable and the light with it. The box now goes on and says `not-started`.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'if (radio.bluetooth === "not-started") {' in page
    # Since 0.0.26 the line names no outputs: a box can have a servo as well.
    assert "Its other outputs still " in page
    assert "The cable and the infrared " not in page
    assert '"radio-not-started": ' in page


def test_a_box_whose_radio_is_still_starting_says_so() -> None:
    # Box firmware 0.5.2 switches its radio on a few seconds after it starts.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'if (radio.bluetooth === "starting") {' in page
    assert '"radio-starting": ' in page


def test_an_output_that_raised_on_the_box_is_worded_with_the_error() -> None:
    # Box firmware 0.4.1 answers an output that raised as `error-<name>`.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'var FAILED_RESULT_PREFIX = "error-";' in page
    assert "outputResultWords(outputs[output], output)" in page
    assert "outputResultWords(output[1], output[0])" in page


def test_an_error_on_the_usb_camera_is_the_cameras_not_a_boxs() -> None:
    # 0.2.0 said "the box hit an error firing it (gphoto2-6)" with no box plugged in: a tester's
    # Canon compact, which gphoto2 can list but not fire, read as a broken box.
    page = layer_intervalometer.render_status_page("0.0.0")
    who_failed = 'var whoFailed = { usb: "the camera", webcam: "the webcam" }[output] || "the box";'
    assert who_failed in page
    assert 'return whoFailed + " hit an error firing it (" + error + ")";' in page
    assert '"gphoto2-6": "this camera does not take a picture when asked over USB' in page
    assert "it needs a box, or CHDK on a Canon compact" in page
    assert 'the camera had not confirmed the shot; check its card before trying again' in page


def test_the_print_card_keeps_the_last_prints_counts_once_it_is_over() -> None:
    # On his U1 (0.0.10, 2026-11-29) the card emptied as the printer said complete, before the
    # picture at the end was counted. The newest print's counts now stay until the next print.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "var followed = newestFollowed(status);" in page
    assert '"Last print"' in page
    assert "return newest && !newest.ended ? newest : null;" not in page


def test_a_card_with_unsaved_changes_says_so_and_leaving_asks_first() -> None:
    # On his U1 (2026-11-29) a typed timer change was lost on a reload with nothing saying it had
    # not been saved. Each card now compares its fields with what the service last said.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'var UNSAVED_TEXT = "Not saved yet.";' in page
    assert 'markUnsaved("settings-result", PLAN_SETTINGS);' in page
    assert 'markUnsaved("timer-settings-result", TIMER_SETTINGS);' in page
    assert 'window.addEventListener("beforeunload"' in page


def test_the_next_step_card_starts_hidden_and_keeps_its_answers_on_the_printer() -> None:
    # His calls, 2026-11-29: the card shows only the first thing left, and nothing when all is
    # well; "Yes, it did" is kept for the box it was given on, "OK, got it" for that print.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<section id="next-card" class="card next" hidden>' in page
    assert "acknowledge({ camera_confirmed_on_port: lastStatus.box.port });" in page
    assert "acknowledge({ misses_acknowledged_for: pendingAcknowledgement });" in page
    assert ".cards:has(> .next[hidden]) > .plan { grid-column: span 12; }" in page


def test_an_output_that_did_not_send_holds_nothing_up() -> None:
    # The page cannot know which camera is used: any output that sent is enough to ask the
    # question, as any output that sent makes a shot count in the record.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "if (!lastTestShot || !anySent(lastTestShot.outputs)) {" in page
    assert "Take pictures" not in page.split("function setupStep(box) {")[1].split("function ")[0]


def test_every_guide_a_link_can_ask_for_is_on_the_page() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    titles_block = page.split("var GUIDE_TITLES = {")[1].split("};")[0]
    names = GUIDE_TITLES_PATTERN.findall(titles_block)
    # The servo's since 0.0.26, the camera on USB's since 0.4.0, parking and the U1's own
    # timelapse since 0.4.2, the webcam's since 0.7.1.
    assert len(names) == 12
    for name in names:
        assert f'<details id="guide-{name}" class="guide-section">' in page, name


def test_the_guides_start_folded_and_say_how_to_get_layer_numbers() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<details id="guides" class="card guide">' in page
    assert "SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}" in page


def test_no_two_functions_or_tables_of_the_page_script_share_a_name() -> None:
    # 0.0.12: the Next step card's own missedText replaced the print view's table of the same
    # name in the one shared scope, and the card stopped moving on. Every declaration is unique.
    page = layer_intervalometer.render_status_page("0.0.0")
    script = page.split("<script>")[1]
    # Underscores included (0.0.20): OUTPUT_GUIDES and OUTPUT_LABELS are two names, not one.
    declared = re.findall(r"^  (?:function|var) ([A-Za-z_]+)", script, flags=re.MULTILINE)
    assert len(declared) == len(set(declared)), sorted(
        name for name in set(declared) if declared.count(name) > 1
    )


def test_forgetting_phones_is_posted_relatively_and_asks_twice() -> None:
    # 0.0.13: it cannot be undone from here, so the first press only arms it for a few seconds.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'fetch("./box/forget-phones", {' in page
    assert button_tag(page, "forget-phones").endswith(" disabled>")
    assert "if (Date.now() > forgetArmedUntil) {" in page


def test_going_through_setup_again_scrolls_up_to_the_next_step_card() -> None:
    # His ask on 0.0.12: the card it brings back sits far above the button.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'document.getElementById("next-card").scrollIntoView(' in page


def test_the_box_card_chooses_the_outputs_and_orders_the_codes() -> None:
    # 0.0.20, his calls of 2026-12-02: switches per kind, codes dragged or given a place by number.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<div id="outputs-off" class="switch-rows"><span id="outputs-on"' in page
    assert '<ol id="infrared-codes" class="rows codes"></ol>' in page
    assert button_tag(page, "save-outputs").endswith(" disabled>")
    assert '"outputs_off", "outputs_on", "infrared_codes", "webcam_snapshot_url"' in page
    # 0.0.26, his call of 2026-12-03: the servo has its own switch, off until ticked.
    assert '<span id="outputs-on" class="switch-group"></span></div>' in page
    assert 'var OPT_IN_KINDS = [["servo", "Servo"], ["webcam", "Webcam"]];' in page
    assert "row.draggable = true;" in page
    assert 'place.type = "number";' in page
    assert 'codeList.addEventListener("dragover", dragOverCodes);' in page


def test_the_codes_the_page_offers_are_the_ones_the_settings_take() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    codes_table = page.split("var INFRARED_CODES = [")[1].split("];")[0]
    offered = re.findall(r'\["([a-z]+)", "', codes_table)
    assert tuple(offered) == INFRARED_CODES
    kinds = re.findall(r'\["([a-z]+)", "', page.split("var OUTPUT_KINDS = [")[1].split("];")[0])
    assert tuple(kinds) == OUTPUT_KINDS


def test_the_outputs_card_is_drawn_before_the_saving_script_reads_it() -> None:
    # The saving script's listeners run where they stand and read OUTPUT_SETTINGS.
    script = layer_intervalometer.render_status_page("0.0.0").split("<script>")[1]
    assert script.index("var OUTPUT_SETTINGS") < script.index("var savedSettings")
    assert script.index("var INFRARED_CODES") < script.index("var OUTPUT_SETTINGS")


def test_the_infrared_codes_fold_under_their_firing_order() -> None:
    # 0.0.21, his asks of 2026-12-02: folded, titled by what the list is, no notes on the rows.
    page = layer_intervalometer.render_status_page("0.0.0")
    after_title = page.split('<details class="more"><summary>Infrared firing order')[1]
    fold = after_title.split("</details>")[0]
    assert '<span id="infrared-order" class="hint"></span></summary>' in fold
    assert '<ol id="infrared-codes" class="rows codes"></ol>' in fold
    assert "not yet tried on a camera" not in page
    assert 'setText("infrared-order", sent.length ? sent.join(", ") : "none");' in page


def test_the_usb_camera_hides_its_radio_and_folds_the_outputs() -> None:
    # 0.0.21: no radio. 0.0.22: the choice of outputs does not reach it, but stays reachable for a
    # box: folded, never hidden (his report, 2026-12-02).
    page = layer_intervalometer.render_status_page("0.0.0")
    # 0.6.0: the phone is a row of its own, shown only for a found box with a radio.
    assert '<div id="radio-part" class="device-row" hidden>' in page
    assert "return isCompanion(status.box) || isWebcamDevice(status.box) ? NO_BOX_REPORT" in page
    assert 'document.getElementById("radio-part").hidden = !hasRadio;' in page
    assert '<details id="outputs-fold" class="more" open><summary>What fires on each shot' in page
    assert 'document.getElementById("outputs-fold").open = !forCamera;' in page
    assert 'getElementById("outputs-part").hidden' not in page
    assert 'var COMPANION_BOARD = "usb-camera";' in page


def test_the_two_output_folds_are_side_by_side_not_nested() -> None:
    # 0.0.23, his call of 2026-12-02: the firing order is not inside "What fires on each shot".
    page = layer_intervalometer.render_status_page("0.0.0")
    part = page.split('<div id="outputs-part" class="outputs-part">')[1].split("\n  </div>\n")[0]
    switches_fold = part.split("<details")[1]
    assert "Infrared firing order" not in switches_fold
    assert part.count("<details") == part.count("</details>") == 2
    assert part.index("</details>") < part.index("Infrared firing order")


def test_the_box_card_says_what_faults_the_box_got_past() -> None:
    # 0.0.27, box firmware 0.6.1: in place of reading faults.txt off the box with mpremote.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<span id="box-faults"></span>' in page
    assert 'showFaultsLine("box-faults", box, "the box", "box_faults_cleared");' in page
    assert 'return "No faults since " + since + " started.";' in page
    # 0.6.0: the companion's faults have a line of their own, on its row.
    assert (
        'showFaultsLine("usb-faults", companion, "the companion", "usb_camera_faults_cleared");'
        in page
    )


def test_the_box_faults_card_shows_each_traceback_as_text() -> None:
    # 0.0.27: a traceback is whatever the box wrote, so it never becomes markup.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<details id="faults-card" class="card guide">' in page
    assert "<summary><h2>Faults</h2></summary>" in page
    assert "trace.textContent = fault.trace;" in page
    assert "innerHTML" not in page
    assert 'fetch("./box/faults", ' in page
    assert 'fetch("./box/faults/ask", {' in page
    assert button_tag(page, "ask-faults") == '<button id="ask-faults" class="btn" type="button">'
    assert "Ask now</button>" in page


def test_the_built_in_timelapse_line_is_hidden_unless_the_printer_has_one() -> None:
    # Since 0.3.0 the park macro takes the frames of a U1's own timelapse; nowhere else is there
    # anything to say, so the line starts hidden and shows only when the status names one.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<p id="builtin-park-state" class="hint" hidden></p>' in page
    assert "builtin.recording !== null" in page
    assert 'document.getElementById("builtin-park-state").hidden = !hasOne;' in page


def test_the_built_in_timelapse_line_says_what_parking_costs_and_which_line_to_take_out() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert json.dumps(BUILTIN_PARK_COST) in page
    assert "300 layers add about 23 minutes" in BUILTIN_PARK_COST
    assert json.dumps(STOCK_FRAME_LINE) + ' + " out of the slicer' in page
    assert "update layer-intervalometer-park " in page


def test_a_camera_on_usb_beside_a_box_has_its_own_switch_and_line() -> None:
    # 0.4.0, his calls of 2026-12-09: both fire on every shot unless "Camera on USB" is off.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '["usb", "Camera on USB"]' in page
    # 0.6.0: a row of its own on the box card, shown while the companion is installed.
    assert '<div id="usb-row" class="device-row" hidden>' in page
    assert 'document.getElementById("usb-row").hidden = !companion;' in page
    assert "Whether a camera is plugged in shows after a test shot." in page
    assert 'if (companion && companion.state === "found") { kinds.push("usb"); }' in page


def test_the_wait_before_the_printers_own_frame_is_a_field_shown_with_its_line() -> None:
    # 0.5.0, his call of 2026-12-09: a page setting, never below what the printer tests proved.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<input id="builtin-settle-s" type="number" min="1.5" max="10"' in page
    assert 'document.getElementById("builtin-settle-row").hidden =' in page
    assert '!hasOne || builtinChoiceFollowed(builtin) === "in-place";' in page
    assert '"park_dwell_s", "park_way_back",\n    "builtin_settle_s",' in page


def test_the_choice_of_built_in_frames_is_a_plan_setting_shown_with_its_line() -> None:
    # 0.6.3, his call of 2026-12-13: a tester took the parks at every layer for a bug.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<select id="builtin-frames">' in page
    for choice in ("every-frame", "picture-layers", "in-place"):
        assert f'<option value="{choice}">' in page
    assert 'builtin_frames: "text"' in page
    assert '"builtin_frames"\n  ];' in page
    assert 'document.getElementById("builtin-frames-row").hidden = !hasOne;' in page
    assert "update layer-intervalometer-park to 0.3.4" in page


def test_the_print_card_says_when_the_printers_own_timelapse_records_and_where_its_videos_are() -> (
    None
):
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<p id="now-builtin" class="hint" hidden></p>' in page
    assert "The printer's own timelapse is recording this print too" in page
    # Fluidd routes by hash; reached relative to the page's own prefix, never by absolute path.
    assert '<a href="../#/timelapse" target="_blank" rel="noopener">' in page
    assert 'document.getElementById("builtin-videos").hidden = !hasOne;' in page


def test_a_small_picture_left_from_an_earlier_shot_is_said_to_be_one() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<p id="thumbnail-behind" class="notice" hidden></p>' in page
    assert "var THUMBNAIL_WAIT_S = 20;" in page
    assert "thumbnailBehindText(companion.last_shot, kept.thumbnail)" in page
    assert "The USB camera companion's log says why." in page


def test_the_latest_picture_shows_only_with_a_camera_on_usb() -> None:
    # 0.5.0 (his call, 2026-12-10; the tester's ask): a box cannot send pictures back.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<div id="picture-row" class="picture-row" hidden>' in page
    assert 'row.hidden = !(companion && companion.state === "found");' in page
    assert 'image.src = "./latest-picture/" + kind + ".jpg?at="' in page
    assert 'fetch("./latest-picture/fetch", {' in page
    assert 'document.getElementById("fetch-picture").disabled = isUnderway(status.print);' in page


def test_a_camera_that_sends_no_pictures_says_so_in_the_pictures_place() -> None:
    # 0.6.4 with companion 0.4.2: a camera on CHDK, whose pictures cannot be read after the first
    # (Cameron's ELPH 170 IS, 2026-12-13). The caption says where the pictures are instead.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '"chdk-no-pictures": "This camera runs CHDK, which cannot send its pictures' in page
    assert "Every picture is on the camera's card as usual." in page
    assert "return noPicturesText[camera.pictures] || \"\";" in page
    assert 'if (noPictures !== "") { setText("thumbnail-caption", noPictures); return; }' in page
    assert '<div id="picture-actions" class="buttons">' in page
    assert '<p id="picture-hint" class="hint">' in page
    assert '"chdk-no-pictures": noPicturesText["chdk-no-pictures"]' in page


def test_the_box_card_names_the_camera_on_usb_when_the_companion_says() -> None:
    # 0.5.0 with companion 0.3.0 (his call, 2026-12-10): no test shot needed to know.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'return ["ok", camera.model + ", plugged in and switched on.", ""];' in page
    assert 'return ["warn", "No camera found.", USB_ASLEEP_HINT];' in page
    assert "showUsbRow(status.usb_camera);" in page


def test_the_small_picture_is_a_row_of_the_print_card() -> None:
    # 0.6.0 (his calls, 2026-12-11): the picture goes with the print's counts, on its own row.
    page = layer_intervalometer.render_status_page("0.0.0")
    now_card = page.split('<section class="card now">')[1].split("</section>")[0]
    assert '<div id="picture-row" class="picture-row" hidden>' in now_card
    assert now_card.index('class="stats"') < now_card.index('id="picture-row"')
    assert '<img id="latest-thumbnail"' in now_card


def test_the_whole_picture_opens_under_the_first_two_cards_and_closes() -> None:
    # 0.6.0 (his calls, 2026-12-11): across the page, shown when asked for, with a Close button.
    page = layer_intervalometer.render_status_page("0.0.0")
    cards = page.split('<main class="cards">')[1]
    assert cards.index('class="card fold box"') < cards.index('id="whole-picture-card"')
    assert cards.index('id="whole-picture-card"') < cards.index('class="card plan"')
    assert '<section id="whole-picture-card" class="card whole" hidden>' in page
    assert " ".join(button_tag(page, "close-picture").split()) == (
        '<button id="close-picture" class="btn" type="button">'
    )
    assert "wholeCard.hidden = !(wholePictureWanted && kept.picture);" in page
    assert '.whole { grid-column: span 12; }' in page


def test_each_print_shows_each_outputs_count_and_the_misses_of_one_output() -> None:
    # 0.4.0, the mockup of 2026-12-09: "servo 15 of 15", box outputs first, the camera last.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'tally.className = "tally " + (counts.sent === counts.asked ? "ok" : "warn");' in page
    assert 'outputLabel(output) + " " + counts.sent + " of " + counts.asked;' in page
    assert '" Missed by one output: "' in page
    assert "partlyMissedSummary(followed.partly_missed)" in page
    assert ".tally.warn { color: var(--warn); background: var(--warn-bg); }" in page


def test_the_print_card_shows_the_newest_prints_count_per_output() -> None:
    # 0.4.2 (his call, 2026-12-10): the badges sat only in Recent prints, a scroll away.
    page = layer_intervalometer.render_status_page("0.0.0")
    now_card = page.split('<section class="card now">')[1].split("</section>")[0]
    assert '<div id="now-tallies" class="tallies" hidden></div>' in now_card
    assert "showNowTallies(followed);" in page
    assert "var tallies = followed ? outputTallies(followed.by_output) : [];" in page
    assert "var tallies = outputTallies(followed.by_output);" in page


def test_the_camera_on_usb_has_its_own_guide_and_link() -> None:
    # His test of 0.4.0 (2026-12-09): "USB camera" was the one way of firing with no guide.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<details id="guide-usb" class="guide-section"><summary>Camera on USB</summary>' in page
    assert '"usb": "usb"' in page
    assert '<a href="https://github.com/Mauker1/Layer_Intervalometer/blob/main/GUIDE.md' in page
    assert "#75-a-camera-on-the-printers-usb-with-no-box" in page


def test_every_way_of_firing_has_the_same_four_parts_and_its_links() -> None:
    # 0.4.2 (his calls, 2026-12-09): what you need, set it up, check it, if it does not fire.
    page = layer_intervalometer.render_status_page("0.0.0")
    for name in ("cable", "infrared", "servo", "phone", "usb"):
        section = page.split(f'<details id="guide-{name}" class="guide-section">')[1]
        section = section.split("</details>")[0]
        parts = ["What you need", "Set it up", "Check it", "If it does not fire"]
        assert [section.index(f"<h3>{part}</h3>") for part in parts] == sorted(
            section.index(f"<h3>{part}</h3>") for part in parts
        ), name
        assert "GUIDE.md#7" in section, name
        assert "TESTED_HARDWARE.md#" in section, name


def test_parked_pictures_and_the_u1s_own_timelapse_have_their_guides() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<details id="guide-parking" class="guide-section">' in page
    assert "<code>LI_PARK_SHOT LAYER={layer_num}</code>: the same line for Snapmaker Orca" in page
    assert '<details id="guide-builtin-timelapse" class="guide-section">' in page
    assert "TIMELAPSE_TAKE_FRAME</code> out of" in page
    assert "TESTED_HARDWARE.md\" target=\"_blank\" rel=\"noopener\">tested hardware</a>" in page


def test_the_tested_hardware_document_has_the_sections_the_page_links_to() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    document = (Path(__file__).resolve().parents[2] / "TESTED_HARDWARE.md").read_text()
    anchors = set(re.findall(r"TESTED_HARDWARE\.md#([a-z-]+)", page))
    lines = document.splitlines()
    headings = {line[3:].strip().lower() for line in lines if line.startswith("## ")}
    assert anchors and anchors <= headings


def test_the_print_card_has_a_clear_button_posting_to_its_own_route() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'id="clear-print-card"' in page
    assert 'fetch("./print-card/clear"' in page
    assert "newest.started_at < (status.print_card_cleared_at || 0)" in page
    assert "kept[kind].at >= cleared" in page


def test_a_camera_with_no_card_is_warned_of_and_its_shots_are_misses() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "but with no card: the pictures are not kept." in page
    assert '"no-card": "the camera on USB has no card, so the picture was not kept"' in page


def test_a_faults_line_can_be_cleared_and_comes_back_with_a_new_fault() -> None:
    # 0.7.0, his ask of 2026-12-14: a fault shown under a device stayed there for good. Clear keeps
    # the count and the time of the last one; a later fault differs, and shows the line again.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<button id="box-faults-clear"' in page
    assert '<button id="usb-faults-clear"' in page
    assert 'return faults.count + ":" + at;' in page
    assert "savedSettings[clearedSetting] === faultsMark(faults);" in page
    assert '"box_faults_cleared",' in page.split("var ACKNOWLEDGEMENTS = [")[1].split("];")[0]
    assert "faults_cleared" not in FAULTS_VIEW_SCRIPT, "the Faults card keeps every fault"


def test_the_webcam_has_a_row_a_source_and_its_folders() -> None:
    # 0.7.0 (his calls, 2026-12-14): laid out as the camera on USB is.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<div id="webcam-row" class="device-row" hidden>' in page
    assert '<select id="webcam-source-choice">' in page
    assert '<input id="webcam-snapshot-url"' in page
    assert 'fetch("./webcam/sources", {' in page
    assert '<ul id="webcam-folders" class="rows"></ul>' in page
    download = 'download.href = "./webcam/download?folder=" + encodeURIComponent(folder.folder);'
    assert download in page
    assert 'fetch("./webcam/delete", {' in page
    assert 'remove.textContent = asked ? "Delete " + count + " for good" : "Delete";' in page
    assert 'image.src = "./webcam/latest.jpg?at=" + encodeURIComponent(latest.at);' in page


def test_the_webcam_takes_pictures_only_once_ticked() -> None:
    # It writes to the printer's disk, about 140 MB a print (a U1, 2026-12-14).
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '["webcam", "Webcam"]' in page.split("var OPT_IN_KINDS = ")[1].split(";")[0]
    assert "Tick Webcam under What fires " in page


def test_the_webcams_picture_shows_unless_a_camera_on_usb_is_open() -> None:
    # His report, 2026-12-14: the companion installed with no camera open hid the webcam's picture.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "if (webcamLatest && !cameraOnUsbIsOpen(companion)) {" in page
    assert "if (cameraOnUsbIsOpen(status.usb_camera)) {" in page


def test_make_the_video_speaks_the_same_talk_as_the_video_tool() -> None:
    # 0.7.3: the page hands a folder to the video tool's tab; both sides spell each kind of
    # message, and the address marker the tool listens for, the same way, or nothing arrives.
    tool_module = Path(__file__).parents[2] / "video-tool" / "printer_handoff.mjs"
    tool_source = tool_module.read_text(encoding="utf-8")
    tool_kinds = dict(re.findall(r"^  (\w+): '([^']+)',$", tool_source, flags=re.MULTILINE))
    assert tool_kinds == HANDOFF_KINDS
    assert f"OPENED_BY_PRINTER = '{OPENED_BY_PRINTER}'" in tool_source


def test_make_the_video_sends_only_to_the_tool_it_opened_and_reads_pictures_relatively() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert video_tool_origin() == "https://mauker.com.br"
    assert f"var VIDEO_TOOL_ORIGIN = {json.dumps(video_tool_origin())};" in page
    assert json.dumps(VIDEO_TOOL_ADDRESS + OPENED_BY_PRINTER) in page
    # The ready answer is taken only from the tab it opened, from the tool's own origin, and
    # every message goes to that origin and no other ("*" would send to whatever the tab became).
    assert "event.source === videoHandoff.tool" in page
    assert "event.origin === VIDEO_TOOL_ORIGIN" in page
    assert "postMessage(message, VIDEO_TOOL_ORIGIN, handedOver || [])" in page
    assert '"*"' not in page.split("<script>")[1]
    assert '"./webcam/pictures?folder=" + encodeURIComponent(folderName)' in page
    assert '"./webcam/picture?folder=" + encodeURIComponent(folderName)' in page


def test_each_webcam_folder_has_make_the_video_and_a_line_for_how_it_went() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert 'makeVideo.textContent = "Make the video";' in page
    assert "buttons.append(makeVideo, view, download, remove);" in page
    assert '<p id="webcam-video-line" class="sentence" hidden></p>' in page
    assert "startVideoHandoff();" in page


def test_each_webcam_folder_can_be_seen_on_the_page_in_a_card_of_its_own() -> None:
    # 0.7.3: View opens the folder's pictures across the page; each tile loads as it comes into
    # sight and opens whole in a new tab, and the card is not redrawn with every status read.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<section id="webcam-folder-card" class="card whole" hidden>' in page
    assert '<ul id="webcam-folder-pictures" class="picture-grid"></ul>' in page
    assert 'view.textContent = "View";' in page
    assert 'tile.loading = "lazy";' in page
    assert 'link.target = "_blank";' in page and 'link.rel = "noopener";' in page
    assert "startWebcamFolderView();" in page
    show_webcam = page.split("function showWebcam(status) {")[1].split("\n  }\n")[0]
    assert "viewWebcamFolder" not in show_webcam


def test_the_webcam_pictures_say_what_they_take_and_clear_all_asks_twice() -> None:
    # 0.7.3: the folders' count and size and the disk left above them; Clear all posts
    # relatively, only on its second press, and is disabled during a print.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<p id="webcam-storage" class="hint"></p>' in page
    assert 'sizeText(webcam.free_bytes) + " left on its disk."' in page
    assert 'fetch("./webcam/delete-all", {' in page
    assert "if (!webcamClearAsked) {" in page
    assert "clearAll.disabled = printing;" in page


def test_the_second_ask_of_delete_and_clear_all_lasts_a_few_seconds_only() -> None:
    # 0.8.0 (his call of 2026-12-15): unpressed, "for good" goes back to the first words after a
    # few seconds, so a stray press much later is a first press again; asking for one forgets the
    # other's ask. Before 0.8.0 the ask stayed until a second press or a reload.
    page = layer_intervalometer.render_status_page("0.0.0")
    ask = page.split("function askWebcamOnceMore(folderName, clearAll) {")[1].split("\n  }\n")[0]
    assert "clearTimeout(webcamAskTimer);" in ask
    assert "webcamFolderAsked = folderName;" in ask and "webcamClearAsked = clearAll;" in ask
    assert "setTimeout(function () { askWebcamOnceMore(null, false); }" in ask
    assert "var WEBCAM_ASK_LASTS_MS = 5000;" in page
    pressed_buttons = (
        "function clearAllWebcamFolders() {",
        "function deleteWebcamFolder(folderName) {",
    )
    for pressed in pressed_buttons:
        body = page.split(pressed)[1].split("\n  }\n")[0]
        assert "askWebcamOnceMore(" in body
        assert "webcamFolderAsked = " not in body and "webcamClearAsked = " not in body


def test_a_protect_camera_is_a_choice_saved_with_the_outputs_and_its_key_apart() -> None:
    # 0.8.0, his pick B of 2026-12-15: the console, the tick and the camera with the outputs; the
    # key posted on its own to ./webcam/protect/key, from a password field emptied once sent.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<option value="protect">a UniFi Protect camera</option>' in page
    assert '<input id="console-key"\n    type="password" autocomplete="off"' in page
    assert 'fetch("./webcam/" + chosenConsole().path + "/" + path, {' in page
    assert 'path: "protect",' in page
    save_key = page.split("function saveConsoleKey() {")[1].split("\n  }\n")[0]
    assert 'postConsole("key", { key: typed })' in save_key
    assert 'document.getElementById("console-key").value = "";' in save_key
    outputs = page.split("var OUTPUT_SETTINGS = [")[1].split("];")[0]
    assert '"network_camera_id"' in outputs and "key" not in outputs.replace("network", "")


def test_a_home_assistant_camera_is_a_choice_laid_out_as_protects() -> None:
    # 0.8.0, his call of 2026-12-17: the same fields, Home Assistant's words, its own routes, and
    # no port assumed in its address (new Home Assistant OS installs answer on 80).
    page = layer_intervalometer.render_status_page("0.0.0")
    assert '<option value="home_assistant">a camera in Home Assistant</option>' in page
    kinds = page.split("var CONSOLE_KINDS = {")[1].split("\n  };\n")[0]
    assistant = kinds.split("home_assistant: {")[1]
    assert 'path: "home-assistant",' in assistant and 'secret: "Access token",' in assistant
    assert "port included (8123, or none on newer installs)" in assistant
    choose = page.split("function chooseWebcamSource() {")[1].split("\n  }\n")[0]
    assert 'fieldOf("network_camera_id").value = "";' in choose
    assert "Home Assistant has no such camera (404)" in page


def test_the_page_only_ever_shows_whether_a_console_secret_is_set() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    shown = page.split("function showConsoleKey(keySet) {")[1].split("\n  }\n")[0]
    assert '"one is set" : "none set"' in shown
    told = page.split("function consoleKeyIsSetFor(webcam) {")[1].split("\n  }\n")[0]
    assert "webcam.console_keys" in told
    assert "console-key\").value = " not in page.split("function showConsole(webcam) {")[1].split(
        "\n  }\n"
    )[0]


def test_a_protect_camera_with_only_its_small_picture_is_said_on_the_webcam_row() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "The console refuses a full HD snapshot for this camera" in page
    assert '"Last picture" + size' in page and "webcam.last_size[0]" in page
    row_parts = page.split("function consoleRowParts(webcam) {")[1].split("\n  }\n")[0]
    assert "640 x 360" not in row_parts
    assert "if (consoleIsInForce(webcam)) { return consoleRowParts(webcam); }" in page


def test_a_picture_slower_than_the_parks_wait_is_said_with_the_wait_to_set() -> None:
    # 0.8.0, his pick 1 of 2026-12-17: a Tapo C100 through Home Assistant answers after about
    # 2.5 s, longer than the park's default 1.5 s; the row says so for any source.
    page = layer_intervalometer.render_status_page("0.0.0")
    too_short = page.split("function parkWaitIsTooShort(webcam) {")[1].split("\n  }\n")[0]
    assert "savedSettings.park_for_shots" in too_short
    assert "webcam.last_answer_s > savedSettings.park_dwell_s" in too_short
    words = page.split("function parkWaitWords(webcam) {")[1].split("\n  }\n")[0]
    assert "Math.ceil((webcam.last_answer_s + 0.5) * 2) / 2" in words
    row = page.split("function webcamRowParts(webcam) {")[1].split("\n  }\n")[0]
    assert 'parts[0] === "ok" && parkWaitIsTooShort(webcam)' in row
