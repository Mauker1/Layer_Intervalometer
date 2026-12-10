# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The camera, through gphoto2's Python binding (DESIGN.md section 4.8).

Only a camera gphoto2's own detection lists on a `usb:` port is opened, by that port: a serial
port is never named, so a toolhead or the printer's main board is never opened. With several
cameras, the first listed.

On opening, `capturetarget` is set to the memory card where the camera has it (the Canons), so the
pictures stay on the card as they did on the Mac (check 9). Nothing else on the camera is changed.

A camera that leaves USB and comes back (switched off and on, its battery flat, unplugged) gets a
new port, `usb:<bus>,<device>` with a new device number. A handle opened on the old port is dead,
and with the CHDK driver the next call through it crashed the process (`double free or
corruption`, a tester's ELPH 170 IS, 2026-12-09). So before each shot the worker asks whether the
camera is still on its port: gphoto2's own detection, which lists the USB devices and never talks
to the camera (`still_there`).

Since 0.3.0 a file is also read back off the card (`fetch`): its thumbnail after each shot, and
the whole JPEG when the page asks (`latest_picture.py`). Reading a file is what gphoto2's own
`--capture-image-and-download` does after a shot; it changes nothing on the camera.

gphoto2 is imported when a camera is first looked for, not when this module is, so the rest of the
companion loads and is tested on a machine without it. Its errors carry a negative number, which
becomes the reason word `gphoto2-<number>`.
"""

from __future__ import annotations

import logging
from importlib import import_module
from typing import Any

from layer_intervalometer_usb.camera import Camera, CameraError
from layer_intervalometer_usb.latest_picture import LARGEST_PICTURE_BYTES

_log = logging.getLogger("bespok3d.layer_intervalometer_usb")

USB_PORT_PREFIX = "usb:"
TOO_LARGE = "too-large"
CAPTURE_TARGET = "capturetarget"
CARD_WORD = "card"


def open_first_usb_camera() -> Camera | None:
    """The first camera gphoto2 lists on a USB port, opened; None when there is none."""
    gphoto = import_module("gphoto2")
    try:
        detected = listed_cameras(gphoto.Camera.autodetect())
    except gphoto.GPhoto2Error as detect_error:
        raise CameraError(reason_of(detect_error)) from detect_error
    on_usb = [(model, port) for model, port in detected if port.startswith(USB_PORT_PREFIX)]
    if not on_usb:
        return None
    model, port = on_usb[0]
    try:
        camera = opened_camera(gphoto, model, port)
        try:
            chdk = uses_chdk_driver(gphoto, camera)
            if not chdk:
                keep_pictures_on_card(gphoto, camera)
            return GphotoCamera(gphoto, camera, model, chdk, port)
        except gphoto.GPhoto2Error:
            close_camera(gphoto, camera)
            raise
    except gphoto.GPhoto2Error as open_error:
        raise CameraError(reason_of(open_error)) from open_error


def listed_cameras(camera_list: Any) -> list[tuple[str, str]]:
    """(model, port) for each camera detected. Indexed, because iterating the list is deprecated."""
    return [
        (camera_list.get_name(index), camera_list.get_value(index))
        for index in range(len(camera_list))
    ]


def opened_camera(gphoto: Any, model: str, port: str) -> Any:
    """A gphoto2 camera opened on exactly this port, as this model, with pictures kept on card."""
    camera = gphoto.Camera()
    ports = gphoto.PortInfoList()
    ports.load()
    camera.set_port_info(ports[ports.lookup_path(port)])
    models = gphoto.CameraAbilitiesList()
    models.load()
    camera.set_abilities(models[models.lookup_model(model)])
    camera.init()
    return camera


def uses_chdk_driver(gphoto: Any, camera: Any) -> bool:
    try:
        return "PTP2 / CHDK" in str(camera.get_about()).split("\n", 1)[0]
    except gphoto.GPhoto2Error as driver_error:
        if driver_error.code == gphoto.GP_ERROR_NOT_SUPPORTED:
            return False
        raise


def keep_pictures_on_card(gphoto: Any, camera: Any) -> None:
    """Point `capturetarget` at the card, where the camera has that setting at all."""
    config = camera.get_config()
    try:
        target = config.get_child_by_name(CAPTURE_TARGET)
    except gphoto.GPhoto2Error:
        return
    choices = [target.get_choice(index) for index in range(target.count_choices())]
    card_choices = [choice for choice in choices if CARD_WORD in choice.lower()]
    if not card_choices or target.get_value() == card_choices[0]:
        return
    target.set_value(card_choices[0])
    camera.set_config(config)
    _log.info("pictures set to be kept on the camera's card (%s)", card_choices[0])


def reason_of(gphoto_error: Any) -> str:
    return f"gphoto2{gphoto_error.code}"


def close_camera(gphoto: Any, camera: Any) -> None:
    try:
        camera.exit()
    except gphoto.GPhoto2Error as exit_error:
        _log.info("letting the camera go failed: %s", reason_of(exit_error))


class GphotoCamera:
    """One camera opened through gphoto2."""

    def __init__(self, gphoto: Any, camera: Any, model: str, chdk: bool, port: str) -> None:
        self.gphoto = gphoto
        self.camera = camera
        self.model = model
        self.chdk = chdk
        self.port = port

    def still_there(self) -> bool:
        """Still listed on the port it was opened on. A detection that fails proves nothing."""
        try:
            detected = listed_cameras(self.gphoto.Camera.autodetect())
        except self.gphoto.GPhoto2Error:
            return True
        return any(port == self.port for _, port in detected)

    def trigger(self) -> str | None:
        try:
            if self.chdk:
                captured = self.camera.capture(self.gphoto.GP_CAPTURE_IMAGE)
                return f"{captured.folder}/{captured.name}"
            self.camera.trigger_capture()
            return None
        except self.gphoto.GPhoto2Error as trigger_error:
            raise CameraError(reason_of(trigger_error)) from trigger_error

    def next_file_added(self, timeout_ms: int) -> str | None:
        try:
            event_kind, event_detail = self.camera.wait_for_event(timeout_ms)
        except self.gphoto.GPhoto2Error as event_error:
            raise CameraError(reason_of(event_error)) from event_error
        if event_kind != self.gphoto.GP_EVENT_FILE_ADDED:
            return None
        return f"{event_detail.folder}/{event_detail.name}"

    def fetch(self, camera_path: str, whole: bool) -> bytes:
        folder, _, name = camera_path.rpartition("/")
        kind = self.gphoto.GP_FILE_TYPE_NORMAL if whole else self.gphoto.GP_FILE_TYPE_PREVIEW
        try:
            if whole and self.file_size(folder, name) > LARGEST_PICTURE_BYTES:
                raise CameraError(TOO_LARGE)
            camera_file = self.camera.file_get(folder or "/", name, kind)
            return bytes(memoryview(camera_file.get_data_and_size()))
        except self.gphoto.GPhoto2Error as fetch_error:
            raise CameraError(reason_of(fetch_error)) from fetch_error

    def file_size(self, folder: str, name: str) -> int:
        """The file's size as the camera reports it; 0 when it does not say."""
        info = self.camera.file_get_info(folder or "/", name)
        if not info.file.fields & self.gphoto.GP_FILE_INFO_SIZE:
            return 0
        return int(info.file.size)

    def close(self) -> None:
        close_camera(self.gphoto, self.camera)
