# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The uninstall: everything the installer added, in the reverse order, data kept unless asked.

On a U1 it leaves the write layer on and the Wi-Fi link in place: other things may rely on them
by then (DESIGN.md section 4.9). The park macro, when it is there, is taken out too, and Klipper
restarted; that is refused while a print runs, before anything has changed. Since 0.4.2 so is the
USB camera companion, with its environment and its log: it keeps no settings.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from boot_hook import remove_boot_hook
from code_placement import remove_code, remove_path
from companion_placement import uninstall_companion
from install_layout import SERVICE_NAME, SNAPMAKER_U1, InstallLayout, detect_layout, on_disk
from klipper_restart import refuse_while_printing, restart_klipper
from moonraker_services import remove_service_name
from nginx_include import remove_include
from park_macro_placement import bespok3d_has_park, park_macro_is_placed, remove_park_macro
from service_control import remove_boot_file, stop_service
from system_commands import CommandRunner


@dataclass(frozen=True)
class UninstallRequest:
    root: Path
    runner: CommandRunner
    remove_data: bool
    report: Callable[[str], None]


def uninstall(request: UninstallRequest) -> None:
    root, runner = request.root, request.runner
    layout = detect_layout(root, runner)
    if not is_installed(root, layout):
        request.report("Layer Intervalometer is not installed here; nothing was changed.")
        return
    with_park = park_macro_is_placed(root, layout) and not bespok3d_has_park(root)
    if with_park:
        refuse_while_printing(runner, "removing the park macro")
    stop_service(root, layout, runner)
    if uninstall_companion(root, layout, runner):
        request.report("The USB camera companion is removed.")
    remove_boot_file(root, layout, runner)
    remove_boot_hook(root, layout)
    remove_include(root, runner)
    if layout.moonraker_services_file is not None:
        remove_service_name(on_disk(root, layout.moonraker_services_file), SERVICE_NAME)
    remove_code(on_disk(root, layout.code_dir))
    settle_data(request, layout)
    if with_park and remove_park_macro(root, layout):
        request.report("The park macro is removed from printer.cfg.")
        request.report(restart_klipper(runner))
    if bespok3d_has_park(root):
        request.report("The park macro is Bespok3d's, so it is left in place.")
    request.report("Layer Intervalometer is uninstalled.")
    if layout.printer_kind == SNAPMAKER_U1:
        request.report("The U1's write layer and its kept Wi-Fi are left as they are.")


def is_installed(root: Path, layout: InstallLayout) -> bool:
    return on_disk(root, layout.boot_file).exists() or on_disk(root, layout.code_dir).exists()


def settle_data(request: UninstallRequest, layout: InstallLayout) -> None:
    code_dir = on_disk(request.root, layout.code_dir)
    if not request.remove_data:
        request.report(f"The settings and the shot record are kept in {layout.data_dir}.")
        remove_if_empty(code_dir)
        return
    remove_path(on_disk(request.root, layout.data_dir))
    remove_path(on_disk(request.root, layout.log_file))
    remove_if_empty(code_dir)


def remove_if_empty(folder: Path) -> None:
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
