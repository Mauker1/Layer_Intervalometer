# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture and the camera list from a UniFi Protect console, over its own API (since 0.7.4).

Ubiquiti's Integration API (spec 7.2.105; his console runs Protect 7.4.114): every request carries
the key in `X-API-KEY`, on `https://<console>/proxy/protect/integration/v1`. A camera's picture is
`GET /cameras/<id>/snapshot`, the camera list `GET /cameras`. A console comes with a certificate of
its own, which no browser or library trusts; the "own certificate" setting accepts it, as Home
Assistant's integration does, and is on by default.

Measured from The Engineer and his Mac on 2026-12-15 (step 0, DESIGN.md 4.12): the console hands
out a picture it renders afresh about every 0.5 s, so a picture is 0.2 to 0.7 s old whenever it
is asked, quiet or not; a second ask brings the same frame or one as old, so it is asked once.
`highQuality=true` asks for 1080p or more: a G4 Bullet gives 2688 x 1512 either way, a G3 Instant
is refused with 400 "Camera does not support full HD snapshot" and gives only 640 x 360. That
refusal is told apart from any other by its words, and answered with the normal snapshot.
Third-party cameras adopted into Protect are refused full HD the same way; most then give their
normal snapshot, but one of his answered even that with 500 "Unexpected error": the console could
not get a picture from it, which the page says as the console's answer (`protect-http-500`).
"""

from __future__ import annotations

import json
import ssl
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPSHandler, OpenerDirector, ProxyHandler, Request, build_opener

from layer_intervalometer.webcam_snapshot import SNAPSHOT_TIMEOUT_S, SnapshotError, jpeg_answer

INTEGRATION_API = "/proxy/protect/integration/v1"
KEY_HEADER = "X-API-KEY"
FULL_HD_REFUSAL = "does not support full HD"
BAD_REQUEST = 400
LIST_TIMEOUT_S = 5.0
# What the console says, read only to tell the full HD refusal apart; never kept.
LONGEST_REFUSAL_READ = 2048
NO_KEY = "protect-no-key"
NO_CAMERA = "protect-no-camera"
KEY_REFUSED = "protect-key-refused"
CERTIFICATE_REFUSED = "protect-certificate"
FULL_HD_REFUSED = "protect-full-hd-refused"


@dataclass(frozen=True)
class ProtectCamera:
    """One camera of one console, as the settings name it."""

    address: str
    camera_id: str
    own_certificate: bool = True


def console_opener(own_certificate: bool) -> OpenerDirector:
    """Straight to the console, never through a proxy; its own certificate accepted if asked."""
    context = ssl.create_default_context()
    if own_certificate:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return build_opener(ProxyHandler({}), HTTPSHandler(context=context))


def console_request(address: str, path: str, key: str, accept: str) -> Request:
    headers = {KEY_HEADER: key, "Accept": accept}
    return Request(address.rstrip("/") + INTEGRATION_API + path, headers=headers)  # noqa: S310


def refusal_reason(refusal: HTTPError) -> str:
    if refusal.code in (401, 403):
        return KEY_REFUSED
    said = refusal.read(LONGEST_REFUSAL_READ).decode("utf-8", errors="replace")
    if refusal.code == BAD_REQUEST and FULL_HD_REFUSAL in said:
        return FULL_HD_REFUSED
    return f"protect-http-{refusal.code}"


def failure_reason(failure: URLError | OSError) -> str:
    reason = getattr(failure, "reason", failure)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return CERTIFICATE_REFUSED
    return "snapshot-unreachable"


def protect_snapshot(camera: ProtectCamera, key: str, high_quality: bool) -> bytes:
    """The camera's picture as the console has it now. SnapshotError with the reason."""
    if not key:
        raise SnapshotError(NO_KEY)
    if not camera.camera_id:
        raise SnapshotError(NO_CAMERA)
    path = f"/cameras/{quote(camera.camera_id, safe='')}/snapshot"
    if high_quality:
        path += "?highQuality=true"
    request = console_request(camera.address, path, key, "image/jpeg")
    try:
        return jpeg_answer(console_opener(camera.own_certificate), request, SNAPSHOT_TIMEOUT_S)
    except HTTPError as refusal:
        raise SnapshotError(refusal_reason(refusal)) from refusal
    except (URLError, OSError) as failure:
        raise SnapshotError(failure_reason(failure)) from failure


def protect_cameras(address: str, key: str, own_certificate: bool) -> list[dict[str, str]]:
    """The console's cameras, each its id and name. SnapshotError with the reason."""
    if not key:
        raise SnapshotError(NO_KEY)
    request = console_request(address, "/cameras", key, "application/json")
    try:
        with console_opener(own_certificate).open(request, timeout=LIST_TIMEOUT_S) as response:
            listed: Any = json.loads(response.read())
    except HTTPError as refusal:
        raise SnapshotError(refusal_reason(refusal)) from refusal
    except ValueError as failure:
        raise SnapshotError("protect-not-json") from failure
    except (URLError, OSError) as failure:
        raise SnapshotError(failure_reason(failure)) from failure
    cameras = listed if isinstance(listed, list) else []
    return [camera_entry(camera) for camera in cameras if is_listed_camera(camera)]


def is_listed_camera(camera: object) -> bool:
    return isinstance(camera, dict) and bool(camera.get("id"))


def camera_entry(camera: dict[str, Any]) -> dict[str, str]:
    return {"id": str(camera["id"]), "name": str(camera.get("name") or camera["id"])}
