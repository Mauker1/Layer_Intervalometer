# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The park macro: its state read out of an answer, and its own package held to the service.

The macro ships apart, in `park-macro/` at the repo root (DESIGN.md 4.10), so nothing at run time
checks that its variables are the ones the service sets. These tests do: a renamed variable on
either side would arm nothing and fail silently on a printer.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from layer_intervalometer.page_park_view import SLICER_LINE
from layer_intervalometer.park_arming import (
    SelfArming,
    acknowledgement_script,
    arming_script,
    builtin_parks_script,
    builtin_settle_script,
    frames_in_place_script,
    no_builtin_parks_script,
    no_calls_yet_script,
)
from layer_intervalometer.park_macro import (
    KEPT_BY_THE_MACRO,
    LEFT_AT_THE_MACROS_DEFAULT,
    PARK_EVERY,
    PARK_FOR_BUILTIN,
    PARK_MACRO,
    PARK_MACRO_OBJECT,
    PARKS_AHEAD_AT_MOST,
    SET_BY_THE_SERVICE,
    SET_FOR_THE_BUILTIN_TIMELAPSE,
    SET_FOR_THE_WAY_BACK,
    SHOTS_TAKEN,
    ParkMacroState,
    park_macro_in,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PARK_PACKAGE = REPO_ROOT / "park-macro"
PARK_MANIFEST = json.loads((PARK_PACKAGE / "manifest.json").read_text(encoding="utf-8"))
MACRO_FILE = PARK_PACKAGE / "files" / "klipper" / "layer-intervalometer-park.cfg"
MACRO_TEXT = MACRO_FILE.read_text(encoding="utf-8")


def answer_with(variables: object) -> dict[str, object]:
    return {"result": {"status": {"print_stats": {}, PARK_MACRO_OBJECT: variables}}}


def test_the_state_is_read_from_the_macros_variables() -> None:
    answer = answer_with({"park_at_layer": 4, "shot_requests": 2, "parked_layer": 3})
    state = park_macro_in(answer)
    assert state == ParkMacroState(4, 2, 3)
    assert state is not None and state.armed


def test_a_disarmed_macro_is_present_but_not_armed() -> None:
    state = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0}))
    assert state == ParkMacroState(-1, 0, -1)
    assert not state.armed


def test_no_macro_or_a_mangled_one_reads_as_none() -> None:
    assert park_macro_in({"result": {"status": {"print_stats": {}}}}) is None
    assert park_macro_in(answer_with({"park_at_layer": "4", "shot_requests": 0})) is None
    assert park_macro_in(answer_with({"park_at_layer": True, "shot_requests": 0})) is None
    assert park_macro_in("not an answer") is None


def test_the_macro_file_declares_the_macro_the_service_arms() -> None:
    assert f"[gcode_macro {PARK_MACRO}]" in MACRO_TEXT


def test_the_macro_declares_every_variable_the_service_sets_or_reads_and_no_other() -> None:
    declared = set(re.findall(r"^variable_(\w+):", MACRO_TEXT, flags=re.MULTILINE))
    expected = (
        set(SET_BY_THE_SERVICE)
        | set(SET_FOR_THE_BUILTIN_TIMELAPSE)
        | set(SET_FOR_THE_WAY_BACK)
        | set(KEPT_BY_THE_MACRO)
        | set(LEFT_AT_THE_MACROS_DEFAULT)
    )
    assert declared == expected


def test_every_variable_the_arming_sets_is_one_the_macro_declares() -> None:
    script = arming_script(3, (135.5, 267.0), 2.0, 1.5, SelfArming(1, 7))
    set_variables = set(re.findall(r"VARIABLE=(\w+)", script))
    assert set_variables == set(SET_BY_THE_SERVICE)
    assert set(re.findall(r"MACRO=(\w+)", script)) == {PARK_MACRO}


def test_an_older_macro_is_armed_without_the_two_variables_it_does_not_have() -> None:
    # Klipper refuses a script that sets a variable the macro does not declare.
    script = arming_script(3, (135.5, 267.0), 2.0, 1.5)
    assert PARK_EVERY not in script
    assert SHOTS_TAKEN not in script


def test_the_layer_is_set_last_so_the_macro_never_parks_on_half_an_arming() -> None:
    lines = arming_script(3, (135.5, 267.0), 2.0, 1.5, SelfArming(2, 7)).splitlines()
    assert lines[-1].endswith("VARIABLE=park_at_layer VALUE=3")


def test_the_macro_never_retracts_or_extrudes() -> None:
    # The slicer has retracted before it calls the macro, and unretracts after (DESIGN.md 4.10).
    gcode_lines = [line.strip() for line in MACRO_TEXT.splitlines() if line.startswith("    ")]
    moves = [line for line in gcode_lines if re.match(r"G[01]\b", line)]
    assert moves
    assert not [line for line in moves if " E" in line]
    assert not [line for line in gcode_lines if re.match(r"G1[01]\b", line)]


GCODE = MACRO_TEXT[MACRO_TEXT.index("gcode:") :]


def test_the_macro_counts_the_park_only_after_the_head_has_arrived() -> None:
    wait = GCODE.index("M400")
    assert GCODE.index("G1 X{park_x} Y{park_y}") < wait
    assert wait < GCODE.index("VARIABLE=shot_requests")
    assert GCODE.index("VARIABLE=shot_requests") < GCODE.index("G4 P{dwell_ms}")


def test_the_park_goes_at_the_printers_own_limits_and_puts_the_layers_back() -> None:
    # On his U1 (2026-11-30) the park crawled on the first layers: it went at the 500 mm/s/s the
    # slicer had set for them, and at 150 mm/s against the profile's 500 for travel.
    assert "{% set park_accel = own.max_accel %}" in GCODE
    assert "travel_mm_s if travel_mm_s > 0 else own.max_velocity" in GCODE
    assert "variable_travel_mm_s: 0.0" in MACRO_TEXT
    first_move = GCODE.index("G1 Z{lift}")
    raised = GCODE.index("SET_VELOCITY_LIMIT VELOCITY={park_speed}")
    restored = GCODE.index("SET_VELOCITY_LIMIT VELOCITY={held.max_velocity}")
    assert raised < first_move
    assert GCODE.index("RESTORE_GCODE_STATE") < restored


def test_the_service_no_longer_sets_the_speed() -> None:
    assert "travel_mm_s" not in arming_script(3, (135.5, 267.0), 2.0, 1.5)


def test_the_macro_sets_its_next_park_before_it_moves() -> None:
    # Disarmed (-1), or since 0.1.0 armed for the next due layer, before the head goes anywhere:
    # a second call during this park must not park again.
    next_park = GCODE.index("VARIABLE=park_at_layer VALUE={next_park}")
    assert next_park < GCODE.index("SAVE_GCODE_STATE")
    assert "if arms_again else -1 %}" in GCODE


def test_the_macro_arms_itself_only_while_the_service_keeps_up() -> None:
    # 2026-12-05, the Christmas tree: 21 short top layers passed while the service armed one park
    # at a time. The macro now arms the next due layer itself, but a service that stopped
    # acknowledging costs at most PARKS_AHEAD_AT_MOST parks.
    assert f"{{% set parks_ahead_at_most = {PARKS_AHEAD_AT_MOST} %}}" in GCODE
    assert "park_every > 0 and requests - shots_taken < parks_ahead_at_most" in GCODE
    assert "(layer // park_every + 1) * park_every" in GCODE
    assert "variable_park_every: 0" in MACRO_TEXT


def test_the_acknowledgement_sets_only_the_count_of_pictures_taken() -> None:
    assert acknowledgement_script(12) == (
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=shots_taken VALUE=12"
    )


def test_a_macro_from_0_1_0_reads_as_one_that_arms_itself_and_an_older_one_not() -> None:
    newer = park_macro_in(
        answer_with({"park_at_layer": 4, "shot_requests": 2, "park_every": 1, "shots_taken": 2})
    )
    older = park_macro_in(answer_with({"park_at_layer": 4, "shot_requests": 2}))
    assert newer is not None and newer.arms_itself
    assert older is not None and not older.arms_itself


def test_the_readme_gives_the_same_slicer_line_as_the_page() -> None:
    readme = (PARK_PACKAGE / "doc" / "README.md").read_text(encoding="utf-8")
    assert SLICER_LINE in readme
    assert SLICER_LINE in MACRO_TEXT


def test_the_park_package_places_the_macro_and_restarts_klipper() -> None:
    placements = PARK_MANIFEST["install"]["place"]
    assert placements == [
        {"class": "klipper-config", "src": "files/klipper/layer-intervalometer-park.cfg"}
    ]
    assert (PARK_PACKAGE / placements[0]["src"]).is_file()
    assert PARK_MANIFEST["install"]["restart"] == ["klipper"]
    assert set(PARK_MANIFEST["permissions"]) == {"klipper-config", "restart"}


def test_the_park_package_has_a_changelog_entry_for_its_version() -> None:
    changelog = (PARK_PACKAGE / "doc" / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## {PARK_MANIFEST['version']}\n" in changelog


def test_the_park_package_leaves_the_publisher_and_files_to_the_builder() -> None:
    assert PARK_MANIFEST["publisher"] == "PLACEHOLDER"
    assert PARK_MANIFEST["files"] == []


# Since park 0.3.0: the frames of the printer's own built-in timelapse (Snapmaker U1, DESIGN.md
# 4.10). The gate has no Jinja2 (Klipper renders macros with it), so these hold the macro's text;
# its logic is checked on the printer (`b3_shared/claude-handoffs/27`, the printer test).
STOCK_FRAME = "TIMELAPSE_TAKE_FRAME"
GCODE_LINES = [line.strip() for line in GCODE.splitlines() if line.strip()]


def line_before(index: int) -> str:
    return GCODE_LINES[index - 1]


def test_the_built_in_frame_is_only_named_while_the_printers_own_timelapse_records() -> None:
    # On a printer without the `timelapse` object an unknown command would stop the print, so
    # every TIMELAPSE_TAKE_FRAME sits right under a test of builtin_recording.
    assert (
        '{% set builtin_recording = "timelapse" in printer and printer.timelapse.is_active %}'
        in GCODE
    )
    # Since park 0.3.4 three places name it: the frame kept in place at the top of the call, the
    # parked frame, and the frame in place on a call that does not park. Each of the two tests it
    # sits under is true only while the built-in timelapse records.
    assert "{% set frame_in_place = builtin_recording and builtin_in_place > 0 %}" in GCODE
    assert "{% set frame_at_park = builtin_recording and not frame_in_place %}" in GCODE
    frames = [index for index, line in enumerate(GCODE_LINES) if line == STOCK_FRAME]
    assert len(frames) == 3
    kept_in_place, parked_frame, in_place_frame = frames
    assert line_before(kept_in_place) == "{% if frame_in_place %}"
    assert GCODE_LINES[parked_frame - 3 : parked_frame] == [
        "{% if frame_at_park %}",
        "G4 P{builtin_settle_ms}",
        "M400",
    ]
    assert line_before(in_place_frame) == "{% elif frame_at_park %}"


def test_the_built_in_frame_with_no_park_is_taken_in_place_as_the_stock_line_takes_it() -> None:
    # Plugin off, stopped or absent: the same frame, at the same moment, as the stock
    # "Before layer change G-code" line, with no wait for the moves (no M400) and no move.
    in_place = GCODE_LINES[GCODE_LINES.index("{% elif frame_at_park %}") + 1 :]
    assert in_place[:2] == [STOCK_FRAME, "{% endif %}"]


def test_the_park_for_the_built_in_frame_needs_the_services_flag_and_a_spot() -> None:
    assert (
        "{% set builtin_park = frame_at_park and park_for_builtin > 0 and spot_given %}" in GCODE
    )
    assert "{% if shot_due or builtin_park %}" in GCODE
    assert "variable_park_for_builtin: 0" in MACRO_TEXT


def test_a_parked_built_in_frame_is_taken_once_the_head_is_there() -> None:
    parked_frame = GCODE.index(STOCK_FRAME, GCODE.index("G4 P{builtin_settle_ms}"))
    assert GCODE.index("M400") < parked_frame < GCODE.index("G4 P{dwell_ms}")
    assert parked_frame < GCODE.index("RESTORE_GCODE_STATE")


def test_the_built_in_frame_waits_with_the_head_at_rest_before_it_is_asked_for() -> None:
    # On his U1 (2026-12-08), during a print, a frame asked for right after M400 showed the head
    # where the layer ended or on its way: up to about a second old. The wait is a real one: a G4
    # alone only adds time to the motion queue, and the next command runs at once (0.3.1's first
    # try, 600 ms of G4 only, changed nothing).
    settle = GCODE_LINES.index("G4 P{builtin_settle_ms}")
    assert GCODE_LINES[settle + 1 : settle + 3] == ["M400", STOCK_FRAME]
    assert GCODE.index("M400") < GCODE.index("G4 P{builtin_settle_ms}")
    assert "variable_builtin_settle_ms: 1500" in MACRO_TEXT


def test_a_park_for_the_built_in_frame_alone_is_not_counted_and_waits_less() -> None:
    # The service fires the box on the count, so a park it did not ask for must not count. The
    # firmware took 59 to 273 ms from request to saved frame on his U1 (2026-12-08).
    counted = GCODE_LINES.index(
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=shot_requests VALUE={requests}"
    )
    assert GCODE_LINES[counted - 2] == "{% if shot_due %}"
    assert GCODE_LINES[counted + 1 : counted + 4] == [
        "G4 P{dwell_ms}",
        "{% else %}",
        "G4 P{builtin_dwell_ms}",
    ]
    assert "variable_builtin_dwell_ms: 500" in MACRO_TEXT
    next_park = GCODE_LINES.index(
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_at_layer VALUE={next_park}"
    )
    assert line_before(next_park) == "{% if shot_due %}"


def test_the_built_in_parks_set_the_spot_the_lift_and_the_settle_before_the_flag() -> None:
    # The settle from the page since 0.5.0 (his call, 2026-12-09); declared since park 0.3.0.
    lines = builtin_parks_script((135.5, 267.0), 2.0, 2.25).splitlines()
    assert lines == [
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_x VALUE=135.5",
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_y VALUE=267.0",
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=lift_mm VALUE=2.0",
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=builtin_settle_ms VALUE=2250",
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_for_builtin VALUE=1",
    ]
    assert no_builtin_parks_script() == (
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=park_for_builtin VALUE=0"
    )
    declared = set(re.findall(r"^variable_(\w+):", MACRO_TEXT, flags=re.MULTILINE))
    builtin_variables = re.findall(r"VARIABLE=(\w+)", builtin_parks_script((1.0, 2.0), 0.5, 1.5))
    assert set(builtin_variables) <= declared


def test_a_macro_from_0_3_0_reads_as_one_that_takes_the_built_in_frames() -> None:
    newer = park_macro_in(
        answer_with(
            {"park_at_layer": -1, "shot_requests": 0, PARK_FOR_BUILTIN: 1, "park_every": 0}
        )
    )
    older = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0}))
    assert newer is not None and newer.takes_builtin_frames and newer.parks_for_builtin
    assert older is not None and not older.takes_builtin_frames
    assert not older.parks_for_builtin


# Since park 0.3.3: every call notes its LAYER, and the service arms for the call after the latest
# (DESIGN.md 4.10), so one slicer line serves Snapmaker Orca and mainline OrcaSlicer alike.
CALL_NOTED = "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=called_layer VALUE={layer}"


def test_every_call_notes_its_layer_last_parked_or_not() -> None:
    # Last, after the count, at the macro's top level: a call that parked is seen as one first.
    assert GCODE_LINES[-1] == CALL_NOTED
    assert GCODE.splitlines()[-1] == "    " + CALL_NOTED
    assert GCODE.index("VARIABLE=shot_requests") < GCODE.index("VARIABLE=called_layer")
    assert "variable_called_layer: -1" in MACRO_TEXT


def test_a_macro_from_0_3_3_reads_as_one_that_notes_its_calls() -> None:
    newer = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0, "called_layer": 4}))
    older = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0}))
    assert newer is not None and newer.notes_its_calls and newer.called_layer == 4
    assert older is not None and not older.notes_its_calls


def test_a_call_counts_for_this_print_only_up_to_the_printers_layer() -> None:
    called_at = ParkMacroState(-1, 0, -1, 1, 0, None, 4)
    assert called_at.last_call_this_print(4) == 4
    assert called_at.last_call_this_print(9) == 4
    # Higher than the printer's layer, or with no layer to hold it to: left from an earlier print.
    assert called_at.last_call_this_print(3) == -1
    assert called_at.last_call_this_print(None) == -1


def test_a_print_start_puts_the_noted_call_back_to_none() -> None:
    assert no_calls_yet_script() == (
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=called_layer VALUE=-1"
    )


# Since park 0.3.4 (his calls, 2026-12-13, on a tester's report): the built-in frames can all be
# kept where the head is, and the End G-code's call does not take the head back to the print.


def test_a_frame_kept_in_place_is_taken_before_any_move() -> None:
    # Before the park's first line, so the frame shows the print as the stock line would.
    kept_in_place = GCODE.index(STOCK_FRAME)
    assert GCODE.index("{% if frame_in_place %}") < kept_in_place
    assert kept_in_place < GCODE.index("{% if shot_due or builtin_park %}")
    assert kept_in_place < GCODE.index("SAVE_GCODE_STATE")
    assert "variable_builtin_in_place: 0" in MACRO_TEXT


def test_the_frames_kept_in_place_are_never_parked() -> None:
    # Kept in place, a frame is neither parked for (builtin_park) nor taken again at a picture's
    # park or in the call's last branch: both of those sit under frame_at_park.
    assert "{% set builtin_park = frame_at_park and" in GCODE
    assert GCODE.count("{% if builtin_recording %}") == 0
    assert GCODE.count("{% elif builtin_recording %}") == 0


def test_the_end_call_puts_the_state_back_without_moving_the_head_back() -> None:
    assert (
        '{% set layer_count = (printer.print_stats.info.total_layer if "print_stats" in printer '
        "else 0)|default(0, true)|int %}" in GCODE
    )
    assert "{% set print_ends = layer_count > 0 and layer >= layer_count %}" in GCODE
    restore = GCODE_LINES.index("{% if print_ends %}")
    assert GCODE_LINES[restore + 1] == "RESTORE_GCODE_STATE NAME=li_park_shot"
    assert GCODE_LINES[restore + 2] == "{% elif straight_on %}"
    assert GCODE_LINES[restore + 7 : restore + 10] == [
        "{% else %}",
        "RESTORE_GCODE_STATE NAME=li_park_shot MOVE=1 MOVE_SPEED={park_speed}",
        "{% endif %}",
    ]
    # The limits are put back every way, after the state.
    assert GCODE.index("{% if print_ends %}") < GCODE.index("SET_VELOCITY_LIMIT VELOCITY={held")


def test_the_frames_in_place_switch_sets_a_variable_the_macro_declares() -> None:
    declared = set(re.findall(r"^variable_(\w+):", MACRO_TEXT, flags=re.MULTILINE))
    assert frames_in_place_script(True) == (
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=builtin_in_place VALUE=1"
    )
    assert frames_in_place_script(False).endswith("VARIABLE=builtin_in_place VALUE=0")
    assert set(re.findall(r"VARIABLE=(\w+)", frames_in_place_script(True))) <= declared
    assert builtin_settle_script(2.0) == (
        "SET_GCODE_VARIABLE MACRO=LI_PARK_SHOT VARIABLE=builtin_settle_ms VALUE=2000"
    )


def test_a_macro_from_0_3_4_reads_as_one_that_can_keep_the_frames_in_place() -> None:
    newer = park_macro_in(
        answer_with({"park_at_layer": -1, "shot_requests": 0, "builtin_in_place": 1})
    )
    older = park_macro_in(answer_with({"park_at_layer": -1, "shot_requests": 0}))
    assert newer is not None and newer.can_take_frames_in_place and newer.takes_frames_in_place
    assert older is not None and not older.can_take_frames_in_place
    assert not older.takes_frames_in_place
