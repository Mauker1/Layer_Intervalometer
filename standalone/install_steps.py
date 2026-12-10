# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The install, as a list of named steps (DESIGN.md section 4.9).

Everything that can refuse without changing anything runs first. Then the order keeps the printer
whole if a step fails: the code before the web line, the web line (tested by nginx and undone if
refused) before the boot file, and the start last. Running it again updates the code and keeps
the settings and the shot record; on a U1 after a firmware update it is also the repair.

Since 0.0.18 a U1 starts the service at boot from one line in a stock boot script
(`boot_hook.py`): measured on his second U1, a boot script of our own is never run at boot.

Since plugin 0.0.15 the park macro comes along when the person says yes (his calls,
2026-11-29): asked before anything changes, refused while a print runs (placing it restarts
Klipper), placed after the service has started, and Klipper restarted only when something
changed (`park_macro_placement.py`, `klipper_restart.py`).

Since 0.4.2 the USB camera companion comes along too when the person says yes, on a U1 (his calls
of 2026-12-09 and 2026-12-10; `companion_placement.py`): whether it can go on this printer is
settled before anything changes, and it is placed and started after the plugin. The park macro
is left out the same way where Bespok3d has its own copy of it (his call, 2026-12-10).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from boot_files import boot_file_text
from boot_hook import add_boot_hook, check_boot_hook
from code_placement import place_code
from companion_placement import COMPANION_SOURCE, install_companion, why_not_here
from install_layout import (
    PRINTER_CFG_NAME,
    SERVICE_NAME,
    SNAPMAKER_U1,
    InstallLayout,
    detect_layout,
    on_disk,
    refuse_beside_bespok3d,
)
from klipper_restart import refuse_while_printing, restart_klipper
from moonraker_services import add_service_name
from nginx_include import add_include
from nginx_site import moonraker_site, require_apiserver_upstream
from park_macro_placement import MACRO_SOURCE, bespok3d_has_park, place_park_macro
from refusal import InstallRefusedError
from service_command import plugin_version, read_manifest, service_command
from service_control import install_boot_file, start_service, stop_service
from system_commands import CommandRunner, require_success
from write_layer import turn_write_layer_on, write_layer_is_on

LOCATION_FILE = PurePosixPath("files/etc/nginx/locations/layer-intervalometer.conf")


@dataclass(frozen=True)
class InstallRequest:
    root: Path
    source_root: Path
    runner: CommandRunner
    approve_write_layer: Callable[[], bool]
    report: Callable[[str], None]
    approve_park: Callable[[], bool] = lambda: False
    approve_usb: Callable[[], bool] = lambda: False


def install(request: InstallRequest) -> None:
    root, runner = request.root, request.runner
    layout = detect_layout(root, runner)
    refuse_beside_bespok3d(root)
    manifest = read_manifest(request.source_root / "manifest.json")
    service_words = service_command(manifest, layout)
    moonraker_site(root)
    require_apiserver_upstream(root)
    check_boot_hook(root, layout)
    with_park = park_chosen(request, layout)
    with_usb = companion_chosen(request, layout)
    open_write_layer(request, layout)
    stop_service(root, layout, runner)
    place(request, layout)
    prepare_data(request, layout)
    add_include(root, layout.code_dir / LOCATION_FILE, runner)
    install_boot_file(root, layout, boot_file_text(layout, service_words), runner)
    add_boot_hook(root, layout)
    announce_to_moonraker(request, layout)
    start_service(layout, runner)
    if with_park:
        settle_park(request, layout)
    if with_usb:
        request.report(
            install_companion(
                request.root, request.source_root / COMPANION_SOURCE, layout, request.runner
            )
        )
    request.report(
        f"Layer Intervalometer {plugin_version(manifest)} is installed and running. Its page is "
        f"/layer-intervalometer/ on this printer's web address."
    )


def open_write_layer(request: InstallRequest, layout: InstallLayout) -> None:
    if layout.printer_kind != SNAPMAKER_U1 or write_layer_is_on(request.root):
        return
    if not request.approve_write_layer():
        raise InstallRefusedError(
            "The service cannot start at boot on a U1 without its write layer, so nothing was "
            "changed. Run the installer again and answer yes to install."
        )
    request.report(turn_write_layer_on(request.root))
    request.report("The write layer is on. A firmware update turns it off: run this again then.")


def place(request: InstallRequest, layout: InstallLayout) -> None:
    placed = place_code(request.source_root, on_disk(request.root, layout.code_dir))
    if not placed:
        request.report("Run from the installed copy: the code stays, everything else is redone.")


def prepare_data(request: InstallRequest, layout: InstallLayout) -> None:
    on_disk(request.root, layout.data_dir).mkdir(parents=True, exist_ok=True)
    log_file = on_disk(request.root, layout.log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_file.touch()
    if layout.service_owner == "root":
        return
    owned_paths = [str(layout.code_dir), str(layout.data_dir), str(layout.log_file)]
    chowned = request.runner.run(["chown", "-R", f"{layout.service_owner}:", *owned_paths])
    require_success(chowned, f"The files could not be given to {layout.service_owner}")


def announce_to_moonraker(request: InstallRequest, layout: InstallLayout) -> None:
    if layout.moonraker_services_file is None:
        return
    services_file = on_disk(request.root, layout.moonraker_services_file)
    if add_service_name(services_file, SERVICE_NAME):
        request.report("Moonraker lists the service once it restarts next.")


def park_chosen(request: InstallRequest, layout: InstallLayout) -> bool:
    """Whether to place the park macro. Every refusal comes before anything has changed."""
    if not (request.source_root / MACRO_SOURCE).is_file():
        return False
    if bespok3d_has_park(request.root):
        request.report("The park macro was not installed: Bespok3d has it installed already.")
        return False
    if not request.approve_park():
        request.report(
            "The park macro was not installed, so the head is not moved for pictures. Run this "
            "again with --park to add it."
        )
        return False
    printer_cfg = on_disk(request.root, layout.klipper_config_dir / PRINTER_CFG_NAME)
    if not printer_cfg.exists():
        raise InstallRefusedError(
            f"There is no {layout.klipper_config_dir / PRINTER_CFG_NAME} to add the park macro "
            "to. Nothing was changed. Run this again with --no-park."
        )
    refuse_while_printing(request.runner, "installing the park macro")
    return True


def companion_chosen(request: InstallRequest, layout: InstallLayout) -> bool:
    """Whether to install the USB camera companion; where it cannot go, said and left out."""
    source = request.source_root / COMPANION_SOURCE
    if not (source / "manifest.json").is_file():
        return False
    reason = why_not_here(request.root, source, layout, request.runner)
    if reason is not None:
        request.report(f"The USB camera companion was not installed: {reason}.")
        return False
    if not request.approve_usb():
        request.report(
            "The USB camera companion was not installed, so a camera on the printer's USB is not "
            "fired. Run this again with --usb to add it."
        )
        return False
    return True


def settle_park(request: InstallRequest, layout: InstallLayout) -> None:
    if not place_park_macro(request.root, layout, request.source_root):
        request.report("The park macro is in place already.")
        return
    request.report("The park macro is placed and included in printer.cfg.")
    request.report(restart_klipper(request.runner))
