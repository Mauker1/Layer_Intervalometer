# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The key a camera's console asks for (since 0.7.4), kept apart from the settings.

His calls of 2026-12-14 and 15 (DESIGN.md section 4.12): a UniFi Protect console's API key is the
one secret the plugin keeps. It is never in the settings, `/status`, the log or an answer to the
page; the page is told only whether one is set, and offers Replace and Clear. It lives in a file
of its own beside the settings, readable by the service's user alone, written whole and renamed
into place, so a crash leaves the old key or the new one and never half of one.

Without a file (the tests, or a service started without the argument) it lives in memory until a
restart, as the settings do.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

from layer_intervalometer.request_body import BadRequestError

LONGEST_KEY = 512
OWNER_ONLY = 0o600


def checked_key(posted: object) -> str:
    """A key as posted: one word of printable text. BadRequestError, never naming the key."""
    if not isinstance(posted, str) or not posted:
        raise BadRequestError("the key must be text")
    if len(posted) > LONGEST_KEY or not posted.isprintable() or any(c.isspace() for c in posted):
        raise BadRequestError(f"the key must be one word of printable text, {LONGEST_KEY} at most")
    return posted


class NetworkCameraKey:
    """The console's key: read for each picture, saved and cleared from the page."""

    def __init__(self, key_file: Path | None) -> None:
        self.key_file = key_file
        self.lock = threading.Lock()
        self.key_in_memory = ""

    def read(self) -> str:
        with self.lock:
            if self.key_file is None:
                return self.key_in_memory
            try:
                return self.key_file.read_text(encoding="utf-8").strip()
            except OSError:
                return ""

    def is_set(self) -> bool:
        return bool(self.read())

    def save(self, posted: object) -> None:
        key = checked_key(posted)
        with self.lock:
            if self.key_file is None:
                self.key_in_memory = key
                return
            write_owner_only(self.key_file, key)

    def clear(self) -> None:
        with self.lock:
            self.key_in_memory = ""
            if self.key_file is not None:
                self.key_file.unlink(missing_ok=True)


def write_owner_only(key_file: Path, key: str) -> None:
    """Write the key beside its place, readable by its owner alone, then rename it into place."""
    key_file.parent.mkdir(parents=True, exist_ok=True)
    written = key_file.with_name(key_file.name + ".new")
    descriptor = os.open(written, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, OWNER_ONLY)
    try:
        os.fchmod(descriptor, OWNER_ONLY)
        os.write(descriptor, key.encode("utf-8"))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(written, key_file)
