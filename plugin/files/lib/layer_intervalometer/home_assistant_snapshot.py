# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A picture and the camera list from Home Assistant, over its REST API (since 0.7.4).

Every request carries a long-lived access token in `Authorization: Bearer <token>`, made on the
profile page of a Home Assistant user (a user that is not an administrator is enough). A camera's
picture is `GET /api/camera_proxy/<entity id>`; the cameras are the entities in `GET /api/states`
whose id starts `camera.`, named by their `friendly_name`. Home Assistant's address is taken whole,
as the user gives it: new Home Assistant OS installs answer on port 80, older ones on 8123, so no
port is assumed.

Measured on his Home Assistant on 2026-12-17 (step 0, DESIGN.md 4.12): for a UniFi Protect camera
it hands on Protect's own snapshot (a G3 Instant's 640 x 360 on every channel, 0.04 to 0.51 s old,
about 0.14 s a request); for a camera it reads from a stream (a Tapo C100 through its Generic
Camera integration, which has no still image) it opens the stream for each ask and keeps its first
picture, taken about 2.1 s after the ask and answered after about 2.5 s: never stale, but slow,
which the page says against the park's wait. One ask a shot either way.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request

from layer_intervalometer.network_camera import (
    ConsoleCamera,
    certificate_was_refused,
    console_opener,
)
from layer_intervalometer.webcam_snapshot import SNAPSHOT_TIMEOUT_S, SnapshotError, jpeg_answer

CAMERA_ENTITY_START = "camera."
LIST_TIMEOUT_S = 5.0
NO_TOKEN = "home-assistant-no-token"
NO_CAMERA = "home-assistant-no-camera"
TOKEN_REFUSED = "home-assistant-token-refused"
CERTIFICATE_REFUSED = "home-assistant-certificate"


def home_assistant_request(address: str, path: str, token: str, accept: str) -> Request:
    headers = {"Authorization": "Bearer " + token, "Accept": accept}
    return Request(address.rstrip("/") + path, headers=headers)  # noqa: S310


def refusal_reason(refusal: HTTPError) -> str:
    if refusal.code in (401, 403):
        return TOKEN_REFUSED
    return f"home-assistant-http-{refusal.code}"


def failure_reason(failure: URLError | OSError) -> str:
    return CERTIFICATE_REFUSED if certificate_was_refused(failure) else "snapshot-unreachable"


def home_assistant_snapshot(camera: ConsoleCamera, token: str) -> bytes:
    """The camera entity's picture as Home Assistant gives it now. SnapshotError with the reason."""
    if not token:
        raise SnapshotError(NO_TOKEN)
    if not camera.camera_id:
        raise SnapshotError(NO_CAMERA)
    path = "/api/camera_proxy/" + quote(camera.camera_id, safe="")
    request = home_assistant_request(camera.address, path, token, "image/jpeg")
    try:
        return jpeg_answer(console_opener(camera.own_certificate), request, SNAPSHOT_TIMEOUT_S)
    except HTTPError as refusal:
        raise SnapshotError(refusal_reason(refusal)) from refusal
    except (URLError, OSError) as failure:
        raise SnapshotError(failure_reason(failure)) from failure


def home_assistant_cameras(address: str, token: str, own_certificate: bool) -> list[dict[str, str]]:
    """Home Assistant's camera entities, each its id and name. SnapshotError with the reason."""
    if not token:
        raise SnapshotError(NO_TOKEN)
    request = home_assistant_request(address, "/api/states", token, "application/json")
    try:
        with console_opener(own_certificate).open(request, timeout=LIST_TIMEOUT_S) as response:
            listed: Any = json.loads(response.read())
    except HTTPError as refusal:
        raise SnapshotError(refusal_reason(refusal)) from refusal
    except ValueError as failure:
        raise SnapshotError("home-assistant-not-json") from failure
    except (URLError, OSError) as failure:
        raise SnapshotError(failure_reason(failure)) from failure
    entities = listed if isinstance(listed, list) else []
    return [camera_entry(entity) for entity in entities if is_camera_entity(entity)]


def is_camera_entity(entity: object) -> bool:
    if not isinstance(entity, dict):
        return False
    return str(entity.get("entity_id", "")).startswith(CAMERA_ENTITY_START)


def camera_entry(entity: dict[str, Any]) -> dict[str, str]:
    attributes = entity.get("attributes")
    named = attributes.get("friendly_name") if isinstance(attributes, dict) else None
    return {"id": str(entity["entity_id"]), "name": str(named or entity["entity_id"])}
