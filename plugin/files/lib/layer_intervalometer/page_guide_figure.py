# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How a guide's drawing is put on the page, and the shapes several drawings share.

Since 0.6.2 (his call, 2026-12-12) the guides carry small drawings, inline SVG rather than
photos: they load nothing, work with no internet, and show hardware and the printer, which do not
change when the page does. A drawing is never a picture of the page itself, which would go out of
date with the next version.

Every drawing is coloured only by the page's own colours, through the `gd-` classes in
`page_style.py`, so it follows the light and dark themes. Its words are a title the browser reads
out (`role="img"`, `aria-labelledby`), a few short labels, and at most a caption under it.
"""

from __future__ import annotations

DRAWING_WIDTH = 320


def guide_drawing(name: str, height: int, title: str, shapes: str, caption: str = "") -> str:
    """One drawing in a guide section: the figure, its SVG, its title, and a caption if any."""
    title_id = f"drawing-{name}-title"
    under = f'      <figcaption class="hint">{caption}</figcaption>\n' if caption else ""
    return (
        f'    <figure class="guide-drawing" id="drawing-{name}">\n'
        f'      <svg viewBox="0 0 {DRAWING_WIDTH} {height}" role="img"'
        f' aria-labelledby="{title_id}">\n'
        f'        <title id="{title_id}">{title}</title>\n'
        f"{shapes}"
        "      </svg>\n"
        f"{under}"
        "    </figure>\n"
    )


def drawn_text(x: float, y: float, words: str, anchor: str = "start") -> str:
    return (
        f'        <text class="gd-text" x="{x}" y="{y}" text-anchor="{anchor}">{words}</text>\n'
    )


def camera_shape(x: float, y: float) -> str:
    """A camera from the front: its body, the hump on top, and the lens."""
    return (
        f'        <rect class="gd-part" x="{x}" y="{y}" width="84" height="56" rx="6"/>\n'
        f'        <rect class="gd-part" x="{x + 26}" y="{y - 10}" width="32" height="10"'
        ' rx="2"/>\n'
        f'        <circle class="gd-part" cx="{x + 42}" cy="{y + 28}" r="14"/>\n'
    )


def box_shape(x: float, y: float) -> str:
    """The box, as the drawings show it: a labelled block, coloured as one of ours."""
    return (
        f'        <rect class="gd-ours" x="{x}" y="{y}" width="90" height="56" rx="6"/>\n'
        + drawn_text(x + 45, y + 32, "Box", "middle")
    )
