# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The service's working parts, built from the arguments, each on its thread, and stopped.

- The settings store, read by everything else.
- The box watch, which finds the box and keeps an eye on it.
- The shot spacing in front of it: every shot, a layer's, the timer's or the page's, goes
  through it, so the minimum gap is kept whatever asked.
- The print follower, which reads Moonraker and fires for the print, and since 0.0.14 arms the
  park macro through Moonraker for parked shots (its one write, DESIGN.md 4.3).
- The free-running timer, which fires on its own clock and asks the follower whether a print is
  being followed.
- Since 0.7.0 the webcam, held by the box watch and fired beside the box, with its pictures in
  the folder given on the command line and filed under the print being followed. Since 0.8.0 its
  pictures can come from a UniFi Protect camera, the console's key in a file of its own, or from
  a camera Home Assistant knows, its token in a file beside the key's.
- Since 0.10.0 the change announcer, which has Moonraker tell its clients when what a card shows
  has changed.
"""

from __future__ import annotations

import argparse
import threading
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

from layer_intervalometer.background_scripts import BackgroundScripts
from layer_intervalometer.box_watch import BoxWatch
from layer_intervalometer.change_announcer import ChangeAnnouncer, announce_change
from layer_intervalometer.client_summary import client_summary
from layer_intervalometer.fault_history import FaultHistory
from layer_intervalometer.free_running_timer import FreeRunningTimer
from layer_intervalometer.home_assistant_source import (
    TOKEN_FILE_NAME,
    HomeAssistantSource,
    chosen_home_assistant_camera,
)
from layer_intervalometer.job_history import ending_from_history
from layer_intervalometer.moonraker import read_print_status
from layer_intervalometer.moonraker_script import run_gcode_script
from layer_intervalometer.network_camera_key import NetworkCameraKey
from layer_intervalometer.output_choice import chosen_for, webcam_is_chosen
from layer_intervalometer.print_follower import PrintFollower
from layer_intervalometer.printer_reach import read_reach
from layer_intervalometer.protect_source import ProtectSource, chosen_protect_camera
from layer_intervalometer.route_sources import RouteSources
from layer_intervalometer.serial_devices import SERIAL_BY_ID_DIRECTORY
from layer_intervalometer.settings import IntervalometerSettings
from layer_intervalometer.settings_store import SettingsStore
from layer_intervalometer.shot_spacing import ShotSpacer
from layer_intervalometer.webcam_output import WebcamOutput
from layer_intervalometer.webcam_pictures import WebcamPictures


@dataclass(frozen=True)
class ServiceParts:
    """The parts that run on threads of their own, and what the routes are handed."""

    box_watch: BoxWatch
    print_follower: PrintFollower
    timer: FreeRunningTimer
    sources: RouteSources
    announcer: ChangeAnnouncer

    def stop(self) -> None:
        self.announcer.stop()
        self.timer.halt()
        self.print_follower.stop()
        self.box_watch.stop()


def chosen_outputs(box: dict[str, Any], settings: IntervalometerSettings) -> list[str] | None:
    """What a shot fires on this box, from the settings in force when it fires."""
    return chosen_for(box, settings.outputs_off, settings.infrared_codes, settings.outputs_on)


def token_file_beside(key_file: Path | None) -> Path | None:
    """Home Assistant's token file, beside Protect's key file; none when that is in memory."""
    return None if key_file is None else key_file.with_name(TOKEN_FILE_NAME)


def start_thread(target: Callable[[], None], purpose: str) -> None:
    threading.Thread(target=target, name=f"layer-intervalometer-{purpose}", daemon=True).start()


def started_parts(arguments: argparse.Namespace) -> ServiceParts:
    """Build every part and start its thread."""
    settings_store = SettingsStore(arguments.settings_file)
    box_watch = BoxWatch(
        SERIAL_BY_ID_DIRECTORY,
        arguments.box_port,
        output_choice=lambda box: chosen_outputs(box, settings_store.current()),
        fault_history=FaultHistory(arguments.fault_history_file),
    )
    spaced_box = ShotSpacer(box_watch, lambda: settings_store.current().minimum_gap_s)
    print_follower = PrintFollower(
        partial(read_print_status, arguments.moonraker),
        spaced_box,
        settings_store.current,
        arguments.shot_record_file,
    )
    print_follower.look_up_ending = partial(ending_from_history, arguments.moonraker)
    print_follower.parked.run_script = partial(run_gcode_script, arguments.moonraker)
    # The acknowledgements of parked pictures go out from their own thread (0.1.0).
    print_follower.parked.send_in_background = BackgroundScripts(
        partial(run_gcode_script, arguments.moonraker)
    ).send
    print_follower.parked.read_reach = partial(read_reach, arguments.moonraker)
    protect = ProtectSource(
        NetworkCameraKey(arguments.network_camera_key_file),
        lambda: chosen_protect_camera(settings_store.current()),
    )
    home_assistant = HomeAssistantSource(
        NetworkCameraKey(token_file_beside(arguments.network_camera_key_file)),
        lambda: chosen_home_assistant_camera(settings_store.current()),
    )
    box_watch.webcam = WebcamOutput(
        WebcamPictures(arguments.webcam_pictures_dir),
        lambda: settings_store.current().webcam_snapshot_url,
        print_follower.followed_print,
    )
    box_watch.webcam.consoles = (protect, home_assistant)
    box_watch.webcam_wanted = lambda: webcam_is_chosen(
        settings_store.current().outputs_off, settings_store.current().outputs_on
    )
    timer = FreeRunningTimer(
        spaced_box, settings_store.current, lambda: print_follower.tracker.active
    )
    start_thread(box_watch.run, "box")
    start_thread(print_follower.run, "print")
    start_thread(timer.run, "timer")
    sources = RouteSources(
        spaced_box,
        print_follower,
        settings_store,
        timer,
        box_watch.webcam.pictures,
        arguments.moonraker,
        protect,
        home_assistant,
    )
    announcer = ChangeAnnouncer(
        partial(client_summary, sources), partial(announce_change, arguments.moonraker)
    )
    start_thread(announcer.run, "announcer")
    return ServiceParts(box_watch, print_follower, timer, sources, announcer)
