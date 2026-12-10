# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pretend `gphoto2` module with the few names the companion uses, for tests without it.

Shaped after python-gphoto2 2.6's object interface; what a real camera answers is measured with a
real camera, not here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

GP_EVENT_TIMEOUT = 1
GP_EVENT_FILE_ADDED = 2
GP_FILE_TYPE_NORMAL = 1
GP_FILE_TYPE_PREVIEW = 2
GP_FILE_INFO_SIZE = 4


class GPhoto2Error(Exception):
    def __init__(self, code: int) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class Widget:
    choices: list[str]
    value: str

    def count_choices(self) -> int:
        return len(self.choices)

    def get_choice(self, index: int) -> str:
        return self.choices[index]

    def get_value(self) -> str:
        return self.value

    def set_value(self, value: str) -> None:
        self.value = value


@dataclass
class Config:
    children: dict[str, Widget] = field(default_factory=dict)

    def get_child_by_name(self, name: str) -> Widget:
        if name not in self.children:
            raise GPhoto2Error(-2)
        return self.children[name]


class CameraList(list[tuple[str, str]]):
    def get_name(self, index: int) -> str:
        return self[index][0]

    def get_value(self, index: int) -> str:
        return self[index][1]


class Lookup(list[str]):
    def load(self) -> None:
        return None

    def lookup_path(self, path: str) -> int:
        return self.index(path)

    def lookup_model(self, model: str) -> int:
        return self.index(model)


class PretendGphotoCamera:
    """A gphoto2 camera. `pretend_module` makes a subclass holding what each test chose."""

    detected: list[tuple[str, str]] = []
    config: Config = Config()
    opened: list[PretendGphotoCamera] = []

    @classmethod
    def autodetect(cls) -> CameraList:
        return CameraList(cls.detected)

    def __init__(self) -> None:
        self.port = ""
        self.model = ""
        self.config_written: Config | None = None
        self.events: list[tuple[int, Any]] = []
        self.triggered = 0
        self.opened.append(self)

    def set_port_info(self, port: str) -> None:
        self.port = port

    def set_abilities(self, model: str) -> None:
        self.model = model

    def init(self) -> None:
        return None

    def get_about(self) -> str:
        return "PTP2 driver"

    def get_config(self) -> Config:
        return self.config

    def set_config(self, config: Config) -> None:
        self.config_written = config

    def trigger_capture(self) -> None:
        self.triggered += 1

    def wait_for_event(self, timeout_ms: int) -> tuple[int, Any]:
        if self.events:
            return self.events.pop(0)
        return GP_EVENT_TIMEOUT, "timeout"

    def exit(self) -> None:
        return None

    # Each file on the card: (its whole bytes, its thumbnail), by "folder/name".
    files: dict[str, tuple[bytes, bytes]] = {}

    def file_get(self, folder: str, name: str, kind: int) -> Any:
        whole, thumbnail = self.files[f"{folder}/{name}"]
        data = whole if kind == GP_FILE_TYPE_NORMAL else thumbnail
        return SimpleNamespace(get_data_and_size=lambda: memoryview(data))

    def file_get_info(self, folder: str, name: str) -> Any:
        whole, _ = self.files[f"{folder}/{name}"]
        return SimpleNamespace(file=SimpleNamespace(fields=GP_FILE_INFO_SIZE, size=len(whole)))


def pretend_module(detected: list[tuple[str, str]], config: Config | None = None) -> Any:
    """A module whose cameras are `detected`, each with `config` for its settings."""
    opened: list[PretendGphotoCamera] = []
    camera_class = type(
        "Camera",
        (PretendGphotoCamera,),
        {"detected": list(detected), "config": config or Config(), "opened": opened},
    )
    return SimpleNamespace(
        Camera=camera_class,
        GP_CAPTURE_IMAGE=0,
        GP_ERROR_NOT_SUPPORTED=-6,
        PortInfoList=lambda: Lookup(port for _, port in detected),
        CameraAbilitiesList=lambda: Lookup(model for model, _ in detected),
        GPhoto2Error=GPhoto2Error,
        GP_EVENT_FILE_ADDED=GP_EVENT_FILE_ADDED,
        GP_FILE_TYPE_NORMAL=GP_FILE_TYPE_NORMAL,
        GP_FILE_TYPE_PREVIEW=GP_FILE_TYPE_PREVIEW,
        GP_FILE_INFO_SIZE=GP_FILE_INFO_SIZE,
        opened=opened,
    )
