# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The guides' drawings (0.6.2): where each one sits, what it says, and what it never does."""

from __future__ import annotations

import re

import layer_intervalometer
from layer_intervalometer.page_guide_print_drawings import bed_point

FIRING_SECTIONS = ("cable", "infrared", "servo", "phone", "usb", "webcam")
DRAWN_SECTIONS = (*FIRING_SECTIONS, "parking", "layer-numbers")
# A colour written into a drawing rather than taken from the page's palette: it would not follow
# the dark theme.
WRITTEN_COLOUR_PATTERN = re.compile(r"""(?:fill|stroke)\s*[=:]\s*["']?(?:#|rgb|hsl|oklch)""")


def guide_section(page: str, name: str) -> str:
    section = page.split(f'<details id="guide-{name}" class="guide-section">')[1]
    return section.split("</details>")[0]


def guides_card(page: str) -> str:
    return page.split('<details id="guides" class="card guide">')[1].split("\n</details>")[0]


def test_every_drawn_guide_carries_one_drawing_with_a_title_read_out() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    for name in DRAWN_SECTIONS:
        section = guide_section(page, name)
        assert section.count('<figure class="guide-drawing"') == 1, name
        title_id = f"drawing-{name}-title"
        assert f'role="img" aria-labelledby="{title_id}"' in section, name
        title = section.split(f'<title id="{title_id}">')[1].split("</title>")[0]
        assert len(title) > 20, name
    assert guides_card(page).count('<figure class="guide-drawing"') == len(DRAWN_SECTIONS)


def test_a_firing_drawing_sits_between_what_you_need_and_set_it_up() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    for name in (*FIRING_SECTIONS, "parking"):
        section = guide_section(page, name)
        need = section.index("<h3>What you need</h3>")
        drawing = section.index('<figure class="guide-drawing"')
        assert need < drawing < section.index("<h3>Set it up</h3>"), name


def test_the_drawings_load_nothing_and_take_their_colours_from_the_page() -> None:
    card = guides_card(layer_intervalometer.render_status_page("0.0.0"))
    drawings = re.findall(r"<svg .*?</svg>", card, flags=re.DOTALL)
    assert len(drawings) == len(DRAWN_SECTIONS)
    for drawing in drawings:
        assert "href" not in drawing
        assert " src=" not in drawing
        assert "<image" not in drawing
        assert not WRITTEN_COLOUR_PATTERN.search(drawing)


def test_every_class_a_drawing_uses_is_styled() -> None:
    page = layer_intervalometer.render_status_page("0.0.0")
    used = set(re.findall(r'class="(gd-[a-z-]+)"', guides_card(page)))
    assert used
    for css_class in used:
        assert f".{css_class}" in page.split("<style>")[1].split("</style>")[0], css_class


def test_the_camera_on_usb_drawing_says_the_hub_is_optional() -> None:
    # His correction of the drafts, 2026-12-12: a camera alone needs no hub.
    section = guide_section(layer_intervalometer.render_status_page("0.0.0"), "usb")
    assert ">Hub, optional</text>" in section
    assert 'class="gd-optional"' in section
    assert "A camera alone plugs straight in." in section


def test_the_camera_on_usb_guide_points_at_the_print_cards_small_picture() -> None:
    # The "Latest picture" card went in 0.6.0; the guide still sent people to it until 0.6.2.
    page = layer_intervalometer.render_status_page("0.0.0")
    assert "Latest picture card" not in page
    assert "The print card's small picture then shows what it took." in guide_section(page, "usb")


def test_the_park_spot_is_drawn_where_the_service_parks_on_a_u1() -> None:
    # The middle of X and the back edge of the bed mesh: X 135.5, Y 267 (printer_reach.py).
    section = guide_section(layer_intervalometer.render_status_page("0.0.0"), "parking")
    park_x, park_y = bed_point(135.5, 267)
    assert f'class="gd-spot" cx="{park_x}" cy="{park_y}"' in section
    assert bed_point(0, 335) == (40, 22)
    assert park_y < bed_point(135.5, 335 / 2)[1]


def test_the_layer_drawing_shows_layer_zero_and_the_end_in_every_plan() -> None:
    section = guide_section(layer_intervalometer.render_status_page("0.0.0"), "layer-numbers")
    rows = re.findall(r'<rect class="(gd-[a-z]+)" x="(\d+)" y="(\d+)"', section)
    by_row: dict[str, list[tuple[str, int]]] = {}
    for css_class, x, y in rows:
        by_row.setdefault(y, []).append((css_class, int(x)))
    assert len(by_row) == 3
    for cells in by_row.values():
        cells.sort(key=lambda cell: cell[1])
        assert cells[0][0] == "gd-ours"
        assert cells[-1][0] == "gd-end"
    every_layer = next(iter(by_row.values()))
    assert all(css_class == "gd-ours" for css_class, _ in every_layer[:-1])


def test_the_webcam_has_its_guide_and_its_drawing() -> None:
    # 0.7.1, his ask of 2026-12-14: a guide like the others, linked as "Webcam" from the box card.
    page = layer_intervalometer.render_status_page("0.0.0")
    section = guide_section(page, "webcam")
    for part in ("What you need", "Set it up", "Check it", "If it does not fire"):
        assert f"<h3>{part}</h3>" in section, part
    assert ">Pictures kept here</text>" in section
    assert 'class="gd-optional"' in section, "the camera on the network is optional"
    assert '"webcam": "Webcam"' in page
    assert '"usb": "usb", "webcam": "webcam"' in page
