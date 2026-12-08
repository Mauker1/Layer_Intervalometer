# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding the box among the serial devices, by the rules of DESIGN.md section 4.3.

The ports that may be spoken to come from `serial_devices.ports_to_try`: the pinned one first,
then every box candidate, never a name that says Klipper and never a numbered device. Each is
opened and sent `hello` and nothing else. The first that answers as a box is kept open; every
other is closed again, and the last one's answer is what the page shows.

After them, the USB camera companion's socket, when its file is there (DESIGN.md section 4.8):
the companion answers as a box does, so a box plugged in wins and the companion is the fallback.
Since 0.2.1 the serial ports alone can be searched too (`find_serial_box`), so a box plugged in
after the companion was found still wins: the box watch asks while it holds the companion.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from layer_intervalometer.box_protocol import FOUND, NOT_ANSWERING, Greeting, greet
from layer_intervalometer.box_reports import report_of
from layer_intervalometer.descriptor_line import DescriptorLine
from layer_intervalometer.serial_devices import SerialDevice, ports_to_try
from layer_intervalometer.serial_line import SerialLine
from layer_intervalometer.socket_line import SocketLine

_log = logging.getLogger("bespok3d.layer_intervalometer")

NO_BOX = "no-box"
COULD_NOT_OPEN = "could-not-open"


@dataclass(frozen=True)
class BoxSearch:
    """What one search came to: the box's open line when one answered, and the page's report."""

    line: DescriptorLine | None
    report: dict[str, Any]


def find_box(
    devices: list[SerialDevice], pinned_port: str | None, companion_socket: str
) -> BoxSearch:
    """Say hello on each port that may be spoken to, then the companion, until one answers."""
    return first_answering(lines_to_try(devices, pinned_port, companion_socket))


def find_serial_box(devices: list[SerialDevice], pinned_port: str | None) -> BoxSearch:
    """Say hello on the serial ports alone, never the companion, until one answers as a box."""
    return first_answering(serial_lines(devices, pinned_port))


LineOpener = Callable[[str], DescriptorLine]


def first_answering(lines: list[tuple[str, LineOpener]]) -> BoxSearch:
    """Try each line in order; the first box kept open, else the last line's report."""
    last_report: dict[str, Any] = {"state": NO_BOX}
    for port_path, opener in lines:
        search = try_line(port_path, opener)
        if search.line is not None:
            return search
        last_report = search.report
    return BoxSearch(None, last_report)


def serial_lines(
    devices: list[SerialDevice], pinned_port: str | None
) -> list[tuple[str, LineOpener]]:
    """The serial ports that may be spoken to, in their order, each opened as a serial line."""
    return [(port_path, SerialLine) for port_path in ports_to_try(devices, pinned_port)]


def lines_to_try(
    devices: list[SerialDevice], pinned_port: str | None, companion_socket: str
) -> list[tuple[str, LineOpener]]:
    """The serial ports in their order, then the companion's socket if its file is there."""
    serial_ports = serial_lines(devices, pinned_port)
    if not Path(companion_socket).exists():
        return serial_ports
    return [*serial_ports, (companion_socket, SocketLine)]


def try_line(port_path: str, opener: LineOpener) -> BoxSearch:
    """Open one line and say hello. Keeps it open if a box answered, closes it otherwise."""
    try:
        line = opener(port_path)
    except OSError as open_error:
        return BoxSearch(
            None, {"state": COULD_NOT_OPEN, "port": port_path, "detail": str(open_error)}
        )
    greeting = greet_safely(line)
    report = report_of(greeting, port_path)
    if greeting.outcome == FOUND:
        _log.info("box found on %s: %s", port_path, report)
        return BoxSearch(line, report)
    line.close()
    return BoxSearch(None, report)


def greet_safely(line: DescriptorLine) -> Greeting:
    """Say hello; a port that fails under it is a device that does not answer."""
    try:
        return greet(line)
    except OSError as line_error:
        _log.info("saying hello on %s failed: %s", line.port_path, line_error)
        return Greeting(NOT_ANSWERING, unexpected_lines=(str(line_error),))
