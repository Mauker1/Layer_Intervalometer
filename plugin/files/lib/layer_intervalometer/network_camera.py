# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A camera asked of the service that keeps it (since 0.8.0): a UniFi Protect console
(`protect_source.py`) or Home Assistant (`home_assistant_source.py`).

What the two share: the camera as the settings name it (the service's address, the camera's id
there, and whether the service's own certificate is accepted), how the service is reached
(straight, never through a proxy), and what each source offers the webcam and the routes. Each
keeps one secret apart from the settings (`network_camera_key.py`): Protect's API key, Home
Assistant's long-lived access token.
"""

from __future__ import annotations

import ssl
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import URLError
from urllib.request import HTTPSHandler, OpenerDirector, ProxyHandler, build_opener

from layer_intervalometer.network_camera_key import NetworkCameraKey


@dataclass(frozen=True)
class ConsoleCamera:
    """One camera of one console or Home Assistant, as the settings name it."""

    address: str
    camera_id: str
    own_certificate: bool = True


def console_opener(own_certificate: bool) -> OpenerDirector:
    """Straight to the service, never through a proxy; its own certificate accepted if asked."""
    context = ssl.create_default_context()
    if own_certificate:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return build_opener(ProxyHandler({}), HTTPSHandler(context=context))


def unreachable_reason(failure: URLError | OSError, service: str) -> str:
    """Why the service did not answer, as `<service>-<why>`: its certificate refused, an https
    address on a server that speaks plain http (his Home Assistant on port 80, 2026-12-17:
    OpenSSL's "wrong version number"), or no answer at all."""
    reason = getattr(failure, "reason", failure)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return f"{service}-certificate"
    if isinstance(reason, ssl.SSLError):
        return f"{service}-not-https"
    return f"{service}-unreachable"


class ConsoleSource(Protocol):
    """What the webcam and the routes ask of a camera's console or of Home Assistant."""

    # The settings' `network_camera_kind` that chooses it, and how the page and the log name
    # where the picture came from: "protect", "UniFi Protect".
    kind: str
    label: str
    key: NetworkCameraKey

    def chosen(self) -> ConsoleCamera | None: ...

    def picture(self, camera: ConsoleCamera) -> bytes | str: ...

    def cameras(self, address: str, own_certificate: bool) -> list[dict[str, str]]: ...

    def report(self) -> dict[str, Any]: ...
