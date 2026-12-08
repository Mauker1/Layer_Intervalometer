# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whether the printer's own built-in timelapse records the print, read out of Moonraker's answer.

On a Snapmaker U1 the built-in camera's timelapse is Snapmaker's Klipper module `timelapse`
(read on the printer, 2026-12-08, DESIGN.md 4.10): its status holds `is_active`, true from the
print's `TIMELAPSE_START` (which the firmware runs only when the print has the timelapse switched
on) to its `TIMELAPSE_STOP`. Any other printer has no such object, and Moonraker leaves an object
it does not know out of a query's answer without complaint, so the same poll asks for it.

The service reads it for the page only: the park macro decides by itself whether to take the
built-in frame (park 0.3.0), and the service never gates anything on this.
"""

from __future__ import annotations

BUILTIN_TIMELAPSE_OBJECT = "timelapse"
BUILTIN_TIMELAPSE_QUERY = f"{BUILTIN_TIMELAPSE_OBJECT}=is_active"


def builtin_timelapse_in(answer: object) -> bool | None:
    """True while the built-in timelapse records, False when not, None with no such object."""
    if not isinstance(answer, dict):
        return None
    result = answer.get("result")
    status = result.get("status") if isinstance(result, dict) else None
    timelapse = status.get(BUILTIN_TIMELAPSE_OBJECT) if isinstance(status, dict) else None
    if not isinstance(timelapse, dict):
        return None
    return timelapse.get("is_active") is True
