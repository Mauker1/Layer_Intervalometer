# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the head goes after a park: straight on from the spot, or back to where it left the print.

His call of 2026-12-18 (DESIGN.md 4.10), after a print with a prime tower placed behind it to
catch the ooze: the macro took the head back to the print after each picture, and only then did
the slicer move it on to the tower, so a drop landed on the print. With park 0.4.0 the macro can
leave the head at the spot instead, and the slicer's own next lines move it on. Snapmaker
Orca writes a Z move and a travel to an absolute X and Y after the line, before it extrudes again
(read in ten sliced files, 1,400 parks, 2026-12-18), so the head goes from the spot straight to
where the next layer starts. "Straight on" is the page's default; "back to the print" stays for a
slicer that does not travel after the line.

One case is held back. The first of those lines in a Snapmaker Orca file is often a spiral lift,
`G3 Z.. I.. J.. P1`: a full circle that starts and ends where the head is. Straight on, the head
is at the spot, and a spot near an axis limit can send that circle past it, which Klipper refuses
and the print stops. The circle's radius is the Z hop over 2 pi tan 3 degrees (a 0.4 mm hop gave
I -0.078 J -1.214, a radius of 1.22 mm, in the files above), so it reaches twice that from the
spot: 2.4 mm for 0.4 mm, about 30 mm for 5 mm. A spot closer than ROOM_FOR_THE_SLICERS_LIFT_MM to
an X or Y limit goes back to the print instead, and the page says why. The spot the service picks
by itself, the back of the bed mesh, has room on a Snapmaker U1 (Y 267 of 332).

The 3 degrees is an assumption, not a reading: it was the angle in his files, and the slicer's
`travel_slope` sets it, so a flatter angle, like a bigger hop, makes a wider circle (a review,
2026-12-18). His call that night: a fixed room that covers a hop of about 5 mm at 3 degrees for
0.9.0, and, in the next version, the hop, its type and the angle read from the print file's own
settings, so the circle is worked out rather than assumed (DESIGN.md 4.10).
"""

from __future__ import annotations

from dataclasses import dataclass

from layer_intervalometer.printer_reach import PrinterReach
from layer_intervalometer.setting_checks import BACK_TO_THE_PRINT

# Room for a spiral lift of a Z hop up to about 5 mm at 3 degrees around the spot (see above).
ROOM_FOR_THE_SLICERS_LIFT_MM = 30.0


@dataclass(frozen=True)
class WayBack:
    """The way back the macro is to be held to, and why it is not the page's choice, if so."""

    back_to_the_print: bool
    held_back_because: str | None = None


def way_back_for(
    chosen: str, spot: tuple[float, float] | str, reach: PrinterReach | None
) -> WayBack:
    """The page's choice as far as the spot allows; back to the print whenever in doubt.

    `spot` is the park spot or the reason there is none: with no spot no park comes, and that
    reason is the park line's to give, so nothing is said here.
    """
    if chosen == BACK_TO_THE_PRINT or isinstance(spot, str) or reach is None:
        return WayBack(back_to_the_print=True)
    too_close = too_close_to_a_limit(spot, reach)
    if too_close is None:
        return WayBack(back_to_the_print=False)
    return WayBack(back_to_the_print=True, held_back_because=too_close)


def too_close_to_a_limit(spot: tuple[float, float], reach: PrinterReach) -> str | None:
    """Why the slicer's spiral lift around this spot could pass an axis limit, or None."""
    spot_x, spot_y = spot
    room = ROOM_FOR_THE_SLICERS_LIFT_MM
    room_x = min(spot_x - reach.x_min, reach.x_max - spot_x)
    room_y = min(spot_y - reach.y_min, reach.y_max - spot_y)
    if room_x >= room and room_y >= room:
        return None
    return (
        f"the park spot (X {spot_x:g}, Y {spot_y:g}) is closer than {room:g} mm to the edge of "
        "what the head can reach, and the slicer's lift after the park could pass it: the head "
        "goes back to the print instead"
    )
