# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The frame process's structures and requests, as the kernel lays them out (0.7.0).

No webcam is opened here. The layouts and request numbers are the ones the probe used on The
Engineer (2026-12-14), which are the kernel's own for a 64-bit system: a mistake in either is a
call the kernel refuses, or worse, so they are held to the kernel's numbers.
"""

from __future__ import annotations

import ctypes
import subprocess
import sys

from layer_intervalometer import webcam_frame


def test_the_structures_have_the_kernels_sizes() -> None:
    assert ctypes.sizeof(webcam_frame.Format) == 208
    assert ctypes.sizeof(webcam_frame.RequestBuffers) == 20
    assert ctypes.sizeof(webcam_frame.Buffer) == 88
    assert webcam_frame.Buffer.location.offset == 64


def test_the_requests_have_the_kernels_numbers() -> None:
    # VIDIOC_S_FMT, VIDIOC_REQBUFS, VIDIOC_QUERYBUF, VIDIOC_QBUF, VIDIOC_DQBUF, STREAMON, STREAMOFF
    requests = [
        webcam_frame.SET_FORMAT, webcam_frame.REQUEST_BUFFERS, webcam_frame.QUERY_BUFFER,
        webcam_frame.QUEUE_BUFFER, webcam_frame.DEQUEUE_BUFFER, webcam_frame.STREAM_ON,
        webcam_frame.STREAM_OFF,
    ]
    assert [hex(request) for request in requests] == [
        "0xc0d05605", "0xc0145608", "0xc0585609", "0xc058560f", "0xc0585611", "0x40045612",
        "0x40045613",
    ]


def test_a_node_that_is_not_a_camera_answers_a_word_and_never_a_picture() -> None:
    # /dev/null takes no video request: the process says so in one word, and ends.
    finished = subprocess.run(
        [sys.executable, "-I", str(webcam_frame.__file__), "/dev/null"],
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert finished.returncode == 0
    assert finished.stdout.startswith(b"error-")
