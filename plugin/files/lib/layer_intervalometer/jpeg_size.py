# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A JPEG's width and height, read from its frame header (since 0.8.0).

A picture from a camera's console is whatever size the console gives: a G4 Bullet 2688 x 1512,
a G3 Instant 640 x 360, third-party cameras adopted into Protect something else (2026-12-15). The
Webcam row says the size the last picture had rather than guessing it. Only the markers are
walked, the picture is not decoded.
"""

from __future__ import annotations

import struct

START_OF_IMAGE = b"\xff\xd8"
# The start-of-frame markers, which carry the size: C0 to CF but for C4 (Huffman tables), C8
# (reserved) and CC (arithmetic coding).
FRAME_MARKERS = frozenset(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
MARKER_START = 0xFF
SEGMENT_HEADER_BYTES = 4
FRAME_HEADER_BYTES = 9


def jpeg_size(picture: bytes) -> tuple[int, int] | None:
    """(width, height), or None when the picture holds no frame header that can be read."""
    if not picture.startswith(START_OF_IMAGE):
        return None
    offset = len(START_OF_IMAGE)
    while offset + SEGMENT_HEADER_BYTES <= len(picture) and picture[offset] == MARKER_START:
        marker = picture[offset + 1]
        (segment_length,) = struct.unpack_from(">H", picture, offset + 2)
        if marker in FRAME_MARKERS:
            return frame_size(picture, offset)
        offset += 2 + segment_length
    return None


def frame_size(picture: bytes, offset: int) -> tuple[int, int] | None:
    if offset + FRAME_HEADER_BYTES > len(picture):
        return None
    height, width = struct.unpack_from(">HH", picture, offset + 5)
    return width, height
