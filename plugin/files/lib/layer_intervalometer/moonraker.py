# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Asking Moonraker how the print is going, over the loopback interface, and nothing else.

One request a poll, `FOLLOW_QUERY`, and never a write here. Since 0.0.9 the same GET also asks
the job history once when a print's ending is in doubt (`job_history.py`). Since 0.0.14 the poll
also reads the park macro's variables (`park_macro.py`); the one write this plugin makes, arming
that macro, is `moonraker_script.py`. Since 0.3.0 it also reads whether the printer's built-in
timelapse records (`builtin_timelapse.py`), for the page.
Moonraker trusts loopback, as print-scheduler relies on, so no key is sent.

Every way the question can fail is an answer rather than an exception, because the caller polls
once a second and a print must never be taken as ended because one reading failed:

- `refused`: Moonraker answered 401 or 403. Its own outcome (DESIGN.md 4.2), because it means
  loopback is not trusted on this printer, which no amount of waiting fixes.
- `error`: any other refusal, or an answer that is not JSON.
- `unreachable`: nothing answered, as while Moonraker restarts.
- `klipper-not-ready`: Moonraker answered without `print_stats`, as while Klipper restarts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from http import HTTPStatus
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from layer_intervalometer.builtin_timelapse import BUILTIN_TIMELAPSE_QUERY, builtin_timelapse_in
from layer_intervalometer.park_macro import PARK_MACRO_QUERY, ParkMacroState, park_macro_in
from layer_intervalometer.print_status import PRINT_STATS_QUERY, PrintStatus, print_status_in

DEFAULT_MOONRAKER_URL = "http://127.0.0.1:7125"

FOLLOW_QUERY = f"{PRINT_STATS_QUERY}&{PARK_MACRO_QUERY}&{BUILTIN_TIMELAPSE_QUERY}"

# A poll is once a second; a slow answer must not hold the next one up for long.
READ_TIMEOUT_S = 3.0

REFUSED = "refused"
ERROR = "error"
UNREACHABLE = "unreachable"
KLIPPER_NOT_READY = "klipper-not-ready"

REFUSING_STATUSES = frozenset({HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN})

# Straight to Moonraker, whatever the environment says: a proxy setting must not carry a loopback
# request off the printer.
LOOPBACK = build_opener(ProxyHandler({}))


@dataclass(frozen=True)
class MoonrakerReading:
    """One reading: the print's status, or the reason there is none."""

    status: PrintStatus | None
    problem: str | None = None
    detail: str = ""
    # None when the printer has no park macro, or when there is no status at all.
    park_macro: ParkMacroState | None = None
    # Whether the built-in timelapse records: None on a printer without one, or with no status.
    builtin_timelapse: bool | None = None


def read_print_status(base_url: str, timeout_s: float = READ_TIMEOUT_S) -> MoonrakerReading:
    """Ask Moonraker for `print_stats` once. Never raises."""
    try:
        answer = fetched_answer(base_url, timeout_s, FOLLOW_QUERY)
    except HTTPError as refusal:
        return refusal_reading(refusal)
    except OSError as unreachable:
        return MoonrakerReading(None, UNREACHABLE, str(unreachable))
    except ValueError as not_json:
        return MoonrakerReading(None, ERROR, f"not JSON: {not_json}")
    return reading_of(answer)


def fetched_answer(base_url: str, timeout_s: float, query: str = PRINT_STATS_QUERY) -> object:
    """Moonraker's decoded answer to one GET. Raises for a refusal, no answer, or not JSON."""
    request = Request(  # noqa: S310  loopback http, the base URL is ours
        f"{base_url.rstrip('/')}{query}", headers={"Accept": "application/json"}
    )
    with LOOPBACK.open(request, timeout=timeout_s) as response:
        return json.loads(response.read().decode("utf-8"))


def refusal_reading(refusal: HTTPError) -> MoonrakerReading:
    problem = REFUSED if refusal.code in REFUSING_STATUSES else ERROR
    return MoonrakerReading(None, problem, f"HTTP {refusal.code}")


def reading_of(answer: object) -> MoonrakerReading:
    status = print_status_in(answer)
    if status is None:
        return MoonrakerReading(None, KLIPPER_NOT_READY)
    return MoonrakerReading(
        status,
        park_macro=park_macro_in(answer),
        builtin_timelapse=builtin_timelapse_in(answer),
    )
