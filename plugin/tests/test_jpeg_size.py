# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A JPEG's size read from its frame header (0.8.0), so the Webcam row says the size a console's
picture really has rather than guessing it."""

from __future__ import annotations

import struct

import pytest
from layer_intervalometer.jpeg_size import jpeg_size

APP0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + bytes(9)
HUFFMAN = b"\xff\xc4" + struct.pack(">H", 4) + bytes(2)


def frame(marker: int, width: int, height: int) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">HBHHB", 11, 8, height, width, 1) + bytes(3)


@pytest.mark.parametrize(("marker", "width", "height"), [(0xC0, 2688, 1512), (0xC2, 640, 360)])
def test_the_size_is_read_past_the_segments_before_the_frame(
    marker: int, width: int, height: int
) -> None:
    picture = b"\xff\xd8" + APP0 + HUFFMAN + frame(marker, width, height) + b"\xff\xd9"
    assert jpeg_size(picture) == (width, height)


@pytest.mark.parametrize(
    "picture",
    [b"", b"not a jpeg", b"\xff\xd8", b"\xff\xd8" + APP0, b"\xff\xd8\xff\xc0\x00\x11\x08"],
)
def test_a_picture_without_a_readable_frame_header_has_no_size(picture: bytes) -> None:
    assert jpeg_size(picture) is None
