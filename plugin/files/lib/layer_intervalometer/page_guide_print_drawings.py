# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The drawings of parked pictures and of layer numbers (0.6.2, his call, 2026-12-12).

The parked drawing is a U1's bed from above, to scale: 271 by 335 mm, the tool docks along the
back at Y 332.2, and the spot the service picks when none is typed, the middle of X at the back
edge of the bed mesh, X 135.5 and Y 267 on his U1 (`printer_reach.py`). The layer drawing shows
which layers get a picture for each plan: every layer, every few layers, and a video of a chosen
length, where the print's own layer count sets the spacing (`video_length.py`).
"""

from __future__ import annotations

from layer_intervalometer.page_guide_figure import drawn_text, guide_drawing

BED_SCALE = 0.42
BED_LEFT, BED_BACK = 40, 22
U1_BED_X_MM, U1_BED_Y_MM = 271, 335
U1_PARK_X_MM, U1_PARK_Y_MM = 135.5, 267

LAYERS_SHOWN = 12
LAYER_STEP = 16
FIRST_LAYER_X = 100
PLAN_ROWS = (("Every layer", 1), ("Every 3 layers", 3), ("Video length", 2))


def bed_point(x_mm: float, y_mm: float) -> tuple[float, float]:
    """A spot on the U1's bed, in the drawing: the back of the bed (high Y) at the top."""
    return (
        round(BED_LEFT + x_mm * BED_SCALE, 1),
        round(BED_BACK + (U1_BED_Y_MM - y_mm) * BED_SCALE, 1),
    )


def leader(from_x: float, from_y: float, words: str) -> str:
    return (
        f'        <path class="gd-leader" d="M{from_x} {from_y} L168 {from_y}"/>\n'
        + drawn_text(172, from_y + 4, words)
    )


BED_WIDTH = round(U1_BED_X_MM * BED_SCALE)
BED_DEPTH = round(U1_BED_Y_MM * BED_SCALE)
PARK_X, PARK_Y = bed_point(U1_PARK_X_MM, U1_PARK_Y_MM)
BED_MIDDLE_X = BED_LEFT + BED_WIDTH / 2
BED_MIDDLE_Y = BED_BACK + BED_DEPTH / 2

PARKED_DRAWING = guide_drawing(
    "parking",
    186,
    "A U1's bed seen from above: the park spot near the back, in front of the tool docks, and the"
    " print in the middle",
    f'        <rect class="gd-part" x="{BED_LEFT}" y="{BED_BACK}" width="{BED_WIDTH}"'
    f' height="{BED_DEPTH}" rx="4"/>\n'
    f'        <rect class="gd-docks" x="{BED_LEFT}" y="{BED_BACK}" width="{BED_WIDTH}"'
    ' height="7" rx="2"/>\n'
    f'        <rect class="gd-print" x="{BED_MIDDLE_X - 9}" y="{BED_MIDDLE_Y - 9}" width="18"'
    ' height="18" rx="2"/>\n'
    f'        <circle class="gd-spot" cx="{PARK_X}" cy="{PARK_Y}" r="5"/>\n'
    + leader(BED_LEFT + BED_WIDTH, BED_BACK + 4, "Tool docks")
    + leader(PARK_X + 6, PARK_Y, "Park spot")
    + leader(BED_MIDDLE_X + 10, BED_MIDDLE_Y, "The print")
    + drawn_text(BED_MIDDLE_X, BED_BACK + BED_DEPTH + 16, "Front", "middle"),
    "A U1 from above. Left to the plugin, the spot is the middle of X at the back edge of the"
    " bed mesh, which on a U1 keeps clear of the tool docks.",
)


def layer_box(css_class: str, cell_x: int, row_y: int) -> str:
    """One layer in a plan's row, coloured by whether it gets a picture."""
    return (
        f'        <rect class="{css_class}" x="{cell_x}" y="{row_y}" width="14" height="16"'
        ' rx="3"/>\n'
    )


def layer_cell(row_y: int, layer: int, every: int) -> str:
    css_class = "gd-ours" if layer % every == 0 else "gd-empty"
    return layer_box(css_class, FIRST_LAYER_X + layer * LAYER_STEP, row_y)


def plan_row(row_number: int, label: str, every: int) -> str:
    row_y = 22 + row_number * 24
    cells = "".join(layer_cell(row_y, layer, every) for layer in range(LAYERS_SHOWN))
    end_x = FIRST_LAYER_X + LAYERS_SHOWN * LAYER_STEP + 8
    return (
        drawn_text(4, row_y + 12, label)
        + cells
        + layer_box("gd-end", end_x, row_y)
    )


END_LABEL_X = FIRST_LAYER_X + LAYERS_SHOWN * LAYER_STEP + 15

LAYER_DRAWING = guide_drawing(
    "layer-numbers",
    100,
    "Which layers get a picture: every layer, every 3 layers, and a video of a chosen length,"
    " each from the empty bed at layer 0, with one more at the end",
    drawn_text(FIRST_LAYER_X, 14, "Layer 0")
    + drawn_text(END_LABEL_X, 14, "End", "middle")
    + "".join(plan_row(number, label, every) for number, (label, every) in enumerate(PLAN_ROWS)),
    "Filled: a picture. Layer 0 is the empty bed, and the finished print gets one more when that"
    " is on. For a video length, the print's own number of layers sets the spacing.",
)
