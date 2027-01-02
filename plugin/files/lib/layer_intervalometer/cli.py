# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Arguments, startup and shutdown."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from types import FrameType
from typing import TextIO

from layer_intervalometer.moonraker import DEFAULT_MOONRAKER_URL
from layer_intervalometer.server import build_server
from layer_intervalometer.service_identity import SERVICE_NAME, SERVICE_VERSION
from layer_intervalometer.service_parts import started_parts

DEFAULT_PORT = 8096


def build_argument_parser() -> argparse.ArgumentParser:
    """Build the argument parser.

    Every option the manifest's service entry passes is one this parser takes, and test_manifest.py
    asserts that, because a rename on one side alone is a service that fails to start on the
    printer and nowhere else. `--box-port` is the one option the manifest does not pass: it is for
    a development machine with no `/dev/serial/by-id`, such as a Mac.
    """
    parser = argparse.ArgumentParser(
        prog=SERVICE_NAME,
        description="One photo per layer, on your own camera.",
    )
    parser.add_argument("--bind", default="127.0.0.1", help="Address to listen on.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Port to listen on.")
    parser.add_argument(
        "--box-port",
        default=None,
        help="A serial port to try first for the box (development only; never a toolhead's).",
    )
    parser.add_argument(
        "--moonraker",
        default=DEFAULT_MOONRAKER_URL,
        help="Moonraker's address, asked how the print is going, and told when a card has "
        "something new to show.",
    )
    parser.add_argument(
        "--settings-file",
        type=Path,
        default=None,
        help="Where the settings are kept. Without it they live in memory until a restart.",
    )
    parser.add_argument(
        "--shot-record-file",
        type=Path,
        default=None,
        help="Where the shot record is kept. Without it it lives in memory until a restart.",
    )
    parser.add_argument(
        "--fault-history-file",
        type=Path,
        default=None,
        help="Where the boxes' faults are kept. Without it they live in memory until a restart.",
    )
    parser.add_argument(
        "--webcam-pictures-dir",
        type=Path,
        default=None,
        help="Where the webcam's pictures are kept, a folder per print. Without it none are.",
    )
    parser.add_argument(
        "--network-camera-key-file",
        type=Path,
        default=None,
        help="Where a camera console's key is kept, readable by this user only; Home Assistant's "
        "token is kept beside it. Without it both live in memory until a restart.",
    )
    return parser


# The name Bespok3d's own plugins log under. Ours is a service in its own process rather than
# code running inside Klipper, so nothing configures logging for it and this module, the entry
# point rather than the library, attaches the handler.
_log = logging.getLogger("bespok3d.layer_intervalometer")

# The layout print-scheduler uses, so two service plugins' logs read alike side by side.
LOG_FORMAT = "%(asctime)s %(name)s: %(message)s"


def start_logging(stream: TextIO | None = None) -> None:
    """Send our log to stdout, which the daemon already captures per plugin.

    Our stdout lands in `var/log/layer-intervalometer.log`, which the daemon sets up, and which is
    where the other service plugins' output goes.
    """
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    ours = logging.getLogger("bespok3d")
    ours.handlers.clear()
    ours.addHandler(handler)
    ours.setLevel(logging.INFO)
    # Ours alone. Attaching to the root logger would adopt every library's output, and
    # propagating would hand our lines to a root handler nobody in this process configured.
    ours.propagate = False


def main(argv: Sequence[str]) -> int:
    """Serve until a signal asks us to stop."""
    arguments = build_argument_parser().parse_args(argv)
    start_logging()
    parts = started_parts(arguments)
    server = build_server(arguments.bind, arguments.port, parts.sources)

    def request_shutdown(signal_number: int, _frame: FrameType | None) -> None:
        # shutdown() blocks until serve_forever returns, and a signal handler runs on the very
        # thread that is inside serve_forever, so calling it here directly deadlocks. Hand it off.
        _log.info("stopping on signal %s", signal_number)
        threading.Thread(target=server.shutdown, name="layer-intervalometer-shutdown").start()

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    _log.info(
        "%s %s listening on %s:%s, moonraker %s",
        SERVICE_NAME,
        SERVICE_VERSION,
        arguments.bind,
        arguments.port,
        arguments.moonraker,
    )
    try:
        server.serve_forever()
    finally:
        server.server_close()
        parts.stop()
    return 0
