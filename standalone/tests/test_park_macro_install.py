# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The park macro through the standalone install, on a pretend U1 and a pretend Klipper host."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from install_runs import PrinterRun
from printer_stand_ins import (
    HOST_PRINTER_CFG,
    PRINTER_CFG,
    U1_FIRMWARE_PRINTER_CFG,
    U1_PRINTER_CFG,
    RecordingRunner,
    pretend_klipper_host,
    pretend_u1,
    unpacked_tarball,
)

from klipper_restart import RESTART_REQUEST, STATE_QUERY
from park_macro_placement import (
    INCLUDE_LINE,
    MACRO_FILE_NAME,
    with_park_include,
    without_park_include,
)
from refusal import InstallRefusedError
from system_commands import CommandOutcome

STATE_COMMAND = f"curl -s --max-time 5 {STATE_QUERY}"
RESTART_COMMAND = f"curl -s --max-time 10 -X POST {RESTART_REQUEST}"
REPO_MACRO = (
    Path(__file__).resolve().parents[2] / "park-macro/files/klipper/layer-intervalometer-park.cfg"
)


def state_answer(state: str) -> CommandOutcome:
    return CommandOutcome(0, json.dumps({"result": {"status": {"print_stats": {"state": state}}}}))


def on_printer(root: Path, printer_path: str) -> Path:
    return root / printer_path.lstrip("/")


@pytest.fixture
def u1_run(tmp_path: Path) -> PrinterRun:
    root = pretend_u1(tmp_path / "printer", write_layer_on=True, screen_wifi=False)
    runner = RecordingRunner(answers={STATE_COMMAND: state_answer("standby")})
    return PrinterRun(root, unpacked_tarball(tmp_path), runner, approve_park=True)


def test_the_include_goes_above_the_save_config_block_once() -> None:
    included = with_park_include(PRINTER_CFG)
    assert included.count(INCLUDE_LINE) == 1
    assert included.index(INCLUDE_LINE) < included.index("#*# <----")
    assert with_park_include(included) == included


def test_taking_the_include_out_gives_the_config_back_exactly() -> None:
    assert without_park_include(with_park_include(PRINTER_CFG)) == PRINTER_CFG
    no_block = "[printer]\nkinematics: cartesian\n"
    assert without_park_include(with_park_include(no_block)) == no_block


def test_on_a_u1_the_macro_and_both_includes_are_placed_and_klipper_restarts(
    u1_run: PrinterRun,
) -> None:
    u1_run.install()

    root = u1_run.root
    placed = on_printer(root, f"/home/lava/printer_data/config/{MACRO_FILE_NAME}")
    assert placed.read_text() == REPO_MACRO.read_text()
    assert INCLUDE_LINE in on_printer(root, U1_PRINTER_CFG).read_text()
    # The firmware's own copy too, or a boot with Advanced mode off would take it away.
    assert INCLUDE_LINE in on_printer(root, U1_FIRMWARE_PRINTER_CFG).read_text()
    assert u1_run.runner.commands[0] == STATE_COMMAND
    assert u1_run.runner.commands[-1] == RESTART_COMMAND
    assert (root / "userdata/layer-intervalometer/park" / MACRO_FILE_NAME).is_file()


def test_running_it_again_does_not_restart_klipper_for_nothing(u1_run: PrinterRun) -> None:
    u1_run.install()
    u1_run.runner.commands.clear()

    u1_run.install()

    assert RESTART_COMMAND not in u1_run.runner.commands
    assert on_printer(u1_run.root, U1_PRINTER_CFG).read_text().count(INCLUDE_LINE) == 1
    assert "The park macro is in place already." in u1_run.reports


def test_saying_no_leaves_printer_cfg_and_klipper_alone(u1_run: PrinterRun) -> None:
    u1_run.approve_park = False

    u1_run.install()

    assert on_printer(u1_run.root, U1_PRINTER_CFG).read_text() == PRINTER_CFG
    assert STATE_COMMAND not in u1_run.runner.commands
    assert RESTART_COMMAND not in u1_run.runner.commands


@pytest.mark.parametrize("state", ["printing", "paused"])
def test_a_running_print_stops_the_install_before_anything_changes(
    u1_run: PrinterRun, state: str
) -> None:
    u1_run.runner.answers[STATE_COMMAND] = state_answer(state)

    with pytest.raises(InstallRefusedError, match=f"A print is {state}"):
        u1_run.install()

    assert not (u1_run.root / "userdata/layer-intervalometer").exists()
    assert on_printer(u1_run.root, U1_PRINTER_CFG).read_text() == PRINTER_CFG
    assert u1_run.runner.commands == [STATE_COMMAND]


def test_no_answer_from_moonraker_stops_the_install_too(u1_run: PrinterRun) -> None:
    u1_run.runner.answers[STATE_COMMAND] = CommandOutcome(7, "Failed to connect")

    with pytest.raises(InstallRefusedError, match="Moonraker did not answer"):
        u1_run.install()

    assert on_printer(u1_run.root, U1_PRINTER_CFG).read_text() == PRINTER_CFG


def test_klipper_not_ready_is_no_print_and_the_install_goes_on(u1_run: PrinterRun) -> None:
    u1_run.runner.answers[STATE_COMMAND] = CommandOutcome(0, '{"result": {"status": {}}}')

    u1_run.install()

    assert INCLUDE_LINE in on_printer(u1_run.root, U1_PRINTER_CFG).read_text()


def test_the_uninstall_takes_it_all_back_out_and_restarts_klipper(u1_run: PrinterRun) -> None:
    u1_run.install()
    u1_run.runner.commands.clear()

    u1_run.uninstall()

    root = u1_run.root
    assert on_printer(root, U1_PRINTER_CFG).read_text() == PRINTER_CFG
    assert on_printer(root, U1_FIRMWARE_PRINTER_CFG).read_text() == PRINTER_CFG
    assert not on_printer(root, f"/home/lava/printer_data/config/{MACRO_FILE_NAME}").exists()
    assert u1_run.runner.commands[0] == STATE_COMMAND
    assert u1_run.runner.commands[-1] == RESTART_COMMAND


def test_the_uninstall_waits_for_a_print_to_end_before_it_changes_anything(
    u1_run: PrinterRun,
) -> None:
    u1_run.install()
    u1_run.runner.answers[STATE_COMMAND] = state_answer("printing")
    u1_run.runner.commands.clear()

    with pytest.raises(InstallRefusedError, match="A print is printing"):
        u1_run.uninstall()

    assert INCLUDE_LINE in on_printer(u1_run.root, U1_PRINTER_CFG).read_text()
    assert (u1_run.root / "userdata/layer-intervalometer/files").is_dir()
    assert u1_run.runner.commands == [STATE_COMMAND]


def bespok3d_installs_its_park(root: Path) -> None:
    on_printer(root, "/userdata/bespok3d/usr/local/plugins/layer-intervalometer-park").mkdir(
        parents=True
    )


def test_bespok3ds_park_leaves_the_macro_out_unasked(u1_run: PrinterRun) -> None:
    # His call, 2026-12-10: a second copy beside Bespok3d's is never placed.
    bespok3d_installs_its_park(u1_run.root)
    u1_run.approve_park = True

    u1_run.install()

    assert on_printer(u1_run.root, U1_PRINTER_CFG).read_text() == PRINTER_CFG
    assert RESTART_COMMAND not in u1_run.runner.commands
    assert "The park macro was not installed: Bespok3d has it installed already." in (
        u1_run.reports
    )


def test_the_uninstall_leaves_bespok3ds_park_alone(u1_run: PrinterRun) -> None:
    u1_run.install()
    bespok3d_installs_its_park(u1_run.root)
    u1_run.runner.commands.clear()

    u1_run.uninstall()

    assert INCLUDE_LINE in on_printer(u1_run.root, U1_PRINTER_CFG).read_text()
    assert STATE_COMMAND not in u1_run.runner.commands
    assert RESTART_COMMAND not in u1_run.runner.commands
    assert "The park macro is Bespok3d's, so it is left in place." in u1_run.reports


def test_on_a_klipper_host_the_macro_goes_beside_its_printer_cfg(tmp_path: Path) -> None:
    root = tmp_path / "printer"
    runner = pretend_klipper_host(root)
    runner.answers[STATE_COMMAND] = state_answer("standby")
    host_run = PrinterRun(root, unpacked_tarball(tmp_path), runner, approve_park=True)

    host_run.install()

    assert INCLUDE_LINE in on_printer(root, HOST_PRINTER_CFG).read_text()
    assert on_printer(root, f"/home/maker/printer_data/config/{MACRO_FILE_NAME}").is_file()
    assert runner.commands[-1] == RESTART_COMMAND
