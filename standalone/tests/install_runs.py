# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An install and an uninstall run against a pretend printer, with what they said kept."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from printer_stand_ins import RecordingRunner

from install_steps import InstallRequest, install
from uninstall_steps import UninstallRequest, uninstall


@dataclass
class PrinterRun:
    root: Path
    source_root: Path
    runner: RecordingRunner
    approve_write_layer: bool = True
    approve_park: bool = False
    approve_usb: bool = False
    reports: list[str] = field(default_factory=list)

    def install(self) -> None:
        install(
            InstallRequest(
                root=self.root,
                source_root=self.source_root,
                runner=self.runner,
                approve_write_layer=lambda: self.approve_write_layer,
                report=self.reports.append,
                approve_park=lambda: self.approve_park,
                approve_usb=lambda: self.approve_usb,
            )
        )

    def uninstall(self, remove_data: bool = False) -> None:
        uninstall(
            UninstallRequest(
                root=self.root,
                runner=self.runner,
                remove_data=remove_data,
                report=self.reports.append,
            )
        )
