# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One frame from a webcam no other program streams, run as a process of its own (since 0.7.0).

`webcam_output.py` runs this file with the system interpreter for each shot, with the webcam's
node, and reads its output: the JPEG, or one word when there is none: `busy` when another
program streams the webcam (the kernel answers EBUSY), `no-frame` when none came in time, or
`error-<name>`. A process of its own, so a driver that hangs in a call costs that process, which
is ended, and never the service; and its memory goes back when it ends.

Standard library only, talking to the kernel's video interface (V4L2) directly: ask for MJPG,
map two buffers, start the stream, take one frame, stop. A webcam's MJPG frame is already a JPEG,
so nothing is encoded. Measured on a U1 with a Logitech C920 (2026-12-14): about 9 MB of buffers
over Python's own 9 MB, 0.25 s to open, the frame within half a second, every frame a whole JPEG
with its Huffman tables; ffmpeg took 141 MB for the same frame, too much for a printer with 256
or 512 MB. The structures are the kernel's, laid out for a 64-bit system, as the printers are.
"""

from __future__ import annotations

import ctypes
import errno
import fcntl
import mmap
import os
import select
import sys

CAPTURE_BUFFER_TYPE = 1
MMAP_MEMORY = 1
ANY_FIELD = 0
MJPG_FOURCC = ord("M") | ord("J") << 8 | ord("P") << 16 | ord("G") << 24
MAPPED_BUFFER_COUNT = 2
FRAME_WAIT_S = 5.0
WANTED_WIDTH = 1920
WANTED_HEIGHT = 1080
JPEG_START = b"\xff\xd8"

BUSY = "busy"
NO_FRAME = "no-frame"
NOT_JPEG = "error-not-jpeg"


class PixFormat(ctypes.Structure):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        (field_name, ctypes.c_uint32)
        for field_name in (
            "width", "height", "pixelformat", "field", "bytesperline", "sizeimage",
            "colorspace", "priv", "flags", "ycbcr_enc", "quantization", "xfer_func",
        )
    ]


class FormatUnion(ctypes.Union):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        ("pix", PixFormat),
        ("raw", ctypes.c_ubyte * 200),
        ("alignment", ctypes.c_uint64),
    ]


class Format(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("fmt", FormatUnion)]  # noqa: RUF012


class RequestBuffers(ctypes.Structure):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        ("count", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("memory", ctypes.c_uint32),
        ("capabilities", ctypes.c_uint32),
        ("flags", ctypes.c_uint8),
        ("reserved", ctypes.c_uint8 * 3),
    ]


class TimeValue(ctypes.Structure):
    _fields_ = [("seconds", ctypes.c_long), ("microseconds", ctypes.c_long)]  # noqa: RUF012


class TimeCode(ctypes.Structure):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        ("type", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("frames", ctypes.c_uint8),
        ("seconds", ctypes.c_uint8),
        ("minutes", ctypes.c_uint8),
        ("hours", ctypes.c_uint8),
        ("userbits", ctypes.c_uint8 * 4),
    ]


class BufferLocation(ctypes.Union):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        ("offset", ctypes.c_uint32),
        ("userptr", ctypes.c_ulong),
        ("planes", ctypes.c_void_p),
        ("fd", ctypes.c_int32),
    ]


class Buffer(ctypes.Structure):
    _fields_ = [  # noqa: RUF012  ctypes reads the layout from this class attribute
        ("index", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("bytesused", ctypes.c_uint32),
        ("flags", ctypes.c_uint32),
        ("field", ctypes.c_uint32),
        ("timestamp", TimeValue),
        ("timecode", TimeCode),
        ("sequence", ctypes.c_uint32),
        ("memory", ctypes.c_uint32),
        ("location", BufferLocation),
        ("length", ctypes.c_uint32),
        ("reserved2", ctypes.c_uint32),
        ("request_fd", ctypes.c_int32),
    ]


def ioctl_number(direction: int, number: int, argument_size: int) -> int:
    return direction << 30 | argument_size << 16 | ord("V") << 8 | number


READ_WRITE = 3
WRITE_ONLY = 1
SET_FORMAT = ioctl_number(READ_WRITE, 5, ctypes.sizeof(Format))
REQUEST_BUFFERS = ioctl_number(READ_WRITE, 8, ctypes.sizeof(RequestBuffers))
QUERY_BUFFER = ioctl_number(READ_WRITE, 9, ctypes.sizeof(Buffer))
QUEUE_BUFFER = ioctl_number(READ_WRITE, 15, ctypes.sizeof(Buffer))
DEQUEUE_BUFFER = ioctl_number(READ_WRITE, 17, ctypes.sizeof(Buffer))
STREAM_ON = ioctl_number(WRITE_ONLY, 18, ctypes.sizeof(ctypes.c_int))
STREAM_OFF = ioctl_number(WRITE_ONLY, 19, ctypes.sizeof(ctypes.c_int))


class FrameMissingError(Exception):
    """No frame came within the wait."""


def ask_for_mjpg(camera_fd: int) -> None:
    wanted = Format(type=CAPTURE_BUFFER_TYPE)
    wanted.fmt.pix.width = WANTED_WIDTH
    wanted.fmt.pix.height = WANTED_HEIGHT
    wanted.fmt.pix.pixelformat = MJPG_FOURCC
    wanted.fmt.pix.field = ANY_FIELD
    fcntl.ioctl(camera_fd, SET_FORMAT, wanted)


def mapped_buffer(camera_fd: int, buffer_index: int) -> mmap.mmap:
    described = Buffer(index=buffer_index, type=CAPTURE_BUFFER_TYPE, memory=MMAP_MEMORY)
    fcntl.ioctl(camera_fd, QUERY_BUFFER, described)
    fcntl.ioctl(camera_fd, QUEUE_BUFFER, described)
    return mmap.mmap(
        camera_fd, described.length, mmap.MAP_SHARED, mmap.PROT_READ,
        offset=described.location.offset,
    )


def mapped_buffers(camera_fd: int) -> list[mmap.mmap]:
    request = RequestBuffers(
        count=MAPPED_BUFFER_COUNT, type=CAPTURE_BUFFER_TYPE, memory=MMAP_MEMORY
    )
    fcntl.ioctl(camera_fd, REQUEST_BUFFERS, request)
    return [mapped_buffer(camera_fd, buffer_index) for buffer_index in range(request.count)]


def one_frame(camera_fd: int, buffers: list[mmap.mmap]) -> bytes:
    readable, _, _ = select.select([camera_fd], [], [], FRAME_WAIT_S)
    if not readable:
        raise FrameMissingError
    filled = Buffer(type=CAPTURE_BUFFER_TYPE, memory=MMAP_MEMORY)
    fcntl.ioctl(camera_fd, DEQUEUE_BUFFER, filled)
    return bytes(buffers[filled.index][: filled.bytesused])


def frame_from(camera_fd: int) -> bytes:
    """Ask, map, stream one frame and stop. The buffers are let go whatever happens."""
    ask_for_mjpg(camera_fd)
    buffers = mapped_buffers(camera_fd)
    stream_type = ctypes.c_int(CAPTURE_BUFFER_TYPE)
    try:
        fcntl.ioctl(camera_fd, STREAM_ON, stream_type)
        return one_frame(camera_fd, buffers)
    finally:
        fcntl.ioctl(camera_fd, STREAM_OFF, stream_type)
        for buffer in buffers:
            buffer.close()


def frame_or_reason(node: str) -> bytes | str:
    """One frame from the webcam, as a JPEG, or the word that says why there is none."""
    camera_fd = os.open(node, os.O_RDWR | os.O_NONBLOCK)
    try:
        frame = frame_from(camera_fd)
    except OSError as refused:
        return BUSY if refused.errno == errno.EBUSY else f"error-{errno_name(refused)}"
    except FrameMissingError:
        return NO_FRAME
    finally:
        os.close(camera_fd)
    return frame if frame.startswith(JPEG_START) else NOT_JPEG


def errno_name(refused: OSError) -> str:
    return errno.errorcode.get(refused.errno or 0, "os")


def main(arguments: list[str]) -> int:
    """Write the JPEG to standard output, or one word when there is none."""
    answer = frame_or_reason(arguments[0])
    sys.stdout.buffer.write(answer if isinstance(answer, bytes) else answer.encode("ascii"))
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
