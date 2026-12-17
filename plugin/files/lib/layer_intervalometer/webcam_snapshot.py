# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture from a snapshot address, and the addresses the printer's webcams list (since 0.7.0).

A snapshot is one GET: the picture the program streaming a webcam already has, at no cost to the
camera. The address is the one a known owner serves (`webcam_owner.py`), or one chosen on the
page from Moonraker's webcam list, or typed there. Moonraker lists addresses as the browser uses
them, most as a path on the printer's own web server (`/webcam/?action=snapshot`): those are
asked of the printer itself, on loopback, never through a proxy. A full address (a camera on the
network) is asked as it is. Only a JPEG is kept.

**Asked twice, the second kept** (0.7.2): on The Engineer, Camera HW Accel's snapshot of the C920
(`/webcam2/snapshot.jpg`) answered the first request after a quiet spell with a picture about two
seconds old, and a request right after it with the picture of that moment (2026-12-14: six of six
second requests showed the head parked, every first request after about ten quiet seconds showed it
still over the print). A picture taken for a park has to be the park's, so the first answer is
thrown away. It costs one more picture over loopback, about 20 ms.

Moonraker's list holds more than cameras: on The Engineer, the printer's screen and the thermal
camera beside the built-in camera (2026-12-14). So nothing is picked from it: the page lists
them and the choice is the user's.
"""

from __future__ import annotations

from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import OpenerDirector, ProxyHandler, Request, build_opener

from layer_intervalometer.moonraker import fetched_answer
from layer_intervalometer.webcam_owner import WEB_ROOT

SNAPSHOT_TIMEOUT_S = 5.0
LIST_TIMEOUT_S = 3.0
WEBCAMS_QUERY = "/server/webcams/list"
JPEG_START = b"\xff\xd8"
# A snapshot is a few hundred kilobytes; past this it is not a snapshot.
LARGEST_SNAPSHOT_BYTES = 20 * 1024 * 1024
DIRECT = build_opener(ProxyHandler({}))


class SnapshotError(Exception):
    """A snapshot that could not be had. `reason` is one word for the shot's record."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def full_address(snapshot_url: str) -> str:
    """A path on the printer's web server as an address on loopback; a full address as it is."""
    if snapshot_url.startswith(("http://", "https://")):
        return snapshot_url
    return f"{WEB_ROOT}/{snapshot_url.lstrip('/')}"


def snapshot_bytes(snapshot_url: str, timeout_s: float = SNAPSHOT_TIMEOUT_S) -> bytes:
    """The picture at the address. Raises SnapshotError with the reason."""
    request = Request(full_address(snapshot_url), headers={"Accept": "image/jpeg"})  # noqa: S310
    try:
        return jpeg_answer(DIRECT, request, timeout_s)
    except HTTPError as refusal:
        raise SnapshotError(f"snapshot-http-{refusal.code}") from refusal
    except (URLError, OSError) as failure:
        raise SnapshotError("snapshot-unreachable") from failure


def jpeg_answer(opener: OpenerDirector, request: Request, timeout_s: float) -> bytes:
    """The JPEG a request answers with; SnapshotError when it is not one. A refusal or a network
    fault is left to the caller, which knows what to call it (0.8.0: shared with Protect)."""
    with opener.open(request, timeout=timeout_s) as response:
        picture = bytes(response.read(LARGEST_SNAPSHOT_BYTES + 1))
    if len(picture) > LARGEST_SNAPSHOT_BYTES or not picture.startswith(JPEG_START):
        raise SnapshotError("snapshot-not-jpeg")
    return picture


def fresh_snapshot_bytes(snapshot_url: str, timeout_s: float = SNAPSHOT_TIMEOUT_S) -> bytes:
    """The picture at the address as it is now: asked twice, the first answer thrown away.

    A first answer that failed is no reason to give up: the second says what is wrong, if anything.
    """
    try:
        snapshot_bytes(snapshot_url, timeout_s)
    except SnapshotError:
        pass
    return snapshot_bytes(snapshot_url, timeout_s)


def snapshot_sources_in(answer: object) -> list[dict[str, str]]:
    """Each webcam Moonraker lists with a snapshot address: its name and that address."""
    webcams = answer.get("result", {}).get("webcams", []) if isinstance(answer, dict) else []
    return [source for source in map(source_of, webcams) if source is not None]


def source_of(webcam: Any) -> dict[str, str] | None:
    if not isinstance(webcam, dict) or not webcam.get("snapshot_url"):
        return None
    name = str(webcam.get("name") or "A webcam")
    return {"name": name, "snapshot_url": str(webcam["snapshot_url"])}


def read_snapshot_sources(moonraker_url: str) -> list[dict[str, str]] | None:
    """Moonraker's webcams with a snapshot address; None when Moonraker did not answer."""
    try:
        return snapshot_sources_in(fetched_answer(moonraker_url, LIST_TIMEOUT_S, WEBCAMS_QUERY))
    except (OSError, ValueError):
        return None
