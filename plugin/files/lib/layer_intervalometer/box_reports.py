# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the box watch learned, in the shape the page reads: a greeting, or a test shot.

Plain dictionaries, because they go out as JSON and nothing on this side reads them back.
"""

from __future__ import annotations

from typing import Any

from layer_intervalometer.box_protocol import Greeting
from layer_intervalometer.box_shot import SHOT_FIRED, ShotResult

# How many unexpected lines a report quotes. The first few say what the device is; more is noise.
QUOTED_LINES = 3

# One device's report for a shot, and the outputs it was asked to fire.
ShotPart = tuple[dict[str, Any], list[str]]


def report_of(greeting: Greeting, port_path: str) -> dict[str, Any]:
    """A greeting as the page shows it."""
    report: dict[str, Any] = {"state": greeting.outcome, "port": port_path}
    if greeting.identity is not None:
        report["firmware"] = greeting.identity.firmware_version
        report["board"] = greeting.identity.board
        report["outputs"] = list(greeting.identity.outputs)
    if greeting.unexpected_lines:
        report["detail"] = quoted(greeting.unexpected_lines)
    return report


def shot_report_of(shot: ShotResult) -> dict[str, Any]:
    """A test shot as the page shows it: the outcome, the shot's number, and each output."""
    report: dict[str, Any] = {"outcome": shot.outcome, "shot": shot.shot_number}
    if shot.output_results:
        report["outputs"] = dict(shot.output_results)
    if shot.unexpected_lines:
        report["detail"] = quoted(shot.unexpected_lines)
    return report


def merged_shot_report(shot_number: int, parts: list[ShotPart]) -> dict[str, Any]:
    """One shot fired at a box and at the USB camera at once (0.4.0), as one report.

    Each part is a device's own report and the outputs it was asked to fire. It is `fired` when
    either device answered; each output keeps its own result, and a device that did not answer
    gives each of its outputs that outcome, so a miss is counted against the output that missed.
    One part is passed on as it is.
    """
    if len(parts) == 1:
        return parts[0][0]
    outputs: dict[str, str] = {}
    for part_report, asked_outputs in parts:
        outputs.update(outputs_of(part_report, asked_outputs))
    fired = [report for report, _ in parts if report.get("outcome") == SHOT_FIRED]
    outcome = SHOT_FIRED if fired else parts[0][0].get("outcome")
    merged: dict[str, Any] = {"outcome": outcome, "shot": shot_number, "outputs": outputs}
    details = [str(report["detail"]) for report, _ in parts if report.get("detail")]
    if details:
        merged["detail"] = " / ".join(details)
    return merged


def outputs_of(part_report: dict[str, Any], asked_outputs: list[str]) -> dict[str, str]:
    """A device's outputs and their results; its outcome for each, when it did not answer."""
    if part_report.get("outcome") == SHOT_FIRED:
        return dict(part_report.get("outputs") or {})
    return {output: str(part_report.get("outcome")) for output in asked_outputs}


def quoted(unexpected_lines: tuple[str, ...]) -> str:
    return " / ".join(unexpected_lines[:QUOTED_LINES])
