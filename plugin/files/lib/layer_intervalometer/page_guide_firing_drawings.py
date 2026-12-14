# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The drawings of the ways of firing (0.6.2, his call and his drafts' review, 2026-12-12; the
webcam's since 0.7.1).

Each one shows what the words around it cannot: which way the cable runs, where the light points,
how the servo's arm meets the button, what the box presses on a phone, and that a hub is optional
for a camera on USB (his correction). The servo's arm is a single-arm horn, round at the screw
and tapering to a rounded tip, as a real one is (his ask): drawn resting just off the button, and
dashed where its turn of about 45 degrees presses it.

The webcam's (0.7.1, his ask of 2026-12-14) shows the two ways a picture reaches the printer: the
webcam on its USB, and, dashed as optional, a camera on the network asked by its snapshot
address; and that the pictures stay on the printer.
"""

from __future__ import annotations

from layer_intervalometer.page_guide_figure import (
    box_shape,
    camera_shape,
    drawn_text,
    guide_drawing,
)

CABLE_DRAWING = guide_drawing(
    "cable",
    134,
    "The box's 2.5 mm jack joined by the shutter cable to the camera's remote socket",
    box_shape(16, 40)
    + drawn_text(110, 30, "2.5 mm jack", "middle")
    + '        <circle class="gd-line" cx="110" cy="68" r="4"/>\n'
    + '        <path class="gd-cable" d="M114 68 C150 68 160 78 204 76"/>\n'
    + '        <rect class="gd-line" x="204" y="72" width="6" height="8" rx="1"/>\n'
    + camera_shape(210, 40)
    + drawn_text(16, 122, "Tip: shutter. Ring: focus. Sleeve: common."),
)

INFRARED_DRAWING = guide_drawing(
    "infrared",
    134,
    "The box's infrared light aimed at the camera's receiver",
    box_shape(16, 40)
    + '        <circle class="gd-signal-fill" cx="112" cy="68" r="5"/>\n'
    + '        <path class="gd-signal" d="M120 64 L200 56 M120 68 L200 68 M120 72 L200 80"/>\n'
    + camera_shape(206, 40)
    + '        <circle class="gd-signal-fill" cx="218" cy="51" r="3"/>\n'
    + drawn_text(16, 122, "Remote release mode, within about 4 m"),
)

SERVO_DRAWING = guide_drawing(
    "servo",
    150,
    "A servo's arm resting just off the camera's shutter button, and turning about 45 degrees"
    " to press it",
    '        <rect class="gd-part" x="16" y="75" width="130" height="60" rx="6"/>\n'
    '        <circle class="gd-part" cx="66" cy="105" r="18"/>\n'
    '        <rect class="gd-part" x="120" y="68" width="18" height="7" rx="2"/>\n'
    '        <rect class="gd-ours" x="161" y="18" width="56" height="28" rx="4"/>\n'
    '        <rect class="gd-ours" x="156" y="28" width="5" height="8" rx="1"/>\n'
    '        <rect class="gd-ours" x="217" y="28" width="5" height="8" rx="1"/>\n'
    + drawn_text(192, 60, "Servo", "middle")
    + '        <path class="gd-signal" d="M167.1 26.2 L122.5 60.5 A3.5 3.5 0 0 0 126.5 66.3'
    ' L174.9 37.8 A7 7 0 0 0 167.1 26.2 Z"/>\n'
    '        <path class="gd-arm" d="M172.3 25.1 L122.7 19.1 A3.5 3.5 0 0 0 121.3 25.9'
    ' L169.7 38.9 A7 7 0 0 0 172.3 25.1 Z"/>\n'
    '        <circle class="gd-line" cx="171" cy="32" r="2.4"/>\n'
    '        <circle class="gd-hole" cx="151.4" cy="28.2" r="1.1"/>\n'
    '        <circle class="gd-hole" cx="141.6" cy="26.3" r="1.1"/>\n'
    '        <circle class="gd-hole" cx="131.8" cy="24.4" r="1.1"/>\n'
    + drawn_text(114, 24, "Rest", "end")
    + drawn_text(114, 62, "Press", "end"),
)

PHONE_DRAWING = guide_drawing(
    "phone",
    140,
    "The box paired with a phone over Bluetooth, pressing the phone's volume up key",
    box_shape(16, 46)
    + '        <path class="gd-wave" d="M122 62 Q130 74 122 86 M134 54 Q146 74 134 94'
    ' M146 46 Q162 74 146 102"/>\n'
    '        <rect class="gd-part" x="220" y="18" width="62" height="112" rx="10"/>\n'
    '        <rect class="gd-part" x="227" y="30" width="48" height="86" rx="3"/>\n'
    '        <circle class="gd-line" cx="251" cy="104" r="6"/>\n'
    '        <rect class="gd-signal-fill" x="215" y="42" width="4" height="18" rx="1"/>\n'
    + drawn_text(210, 34, "Volume up", "end"),
)

USB_DRAWING = guide_drawing(
    "usb",
    82,
    "The camera's own USB cable from the printer to the camera, through a hub if one is used",
    '        <rect class="gd-part" x="16" y="26" width="74" height="44" rx="6"/>\n'
    + drawn_text(53, 52, "Printer", "middle")
    + '        <path class="gd-cable" d="M90 48 L112 48 M216 48 L240 48"/>\n'
    '        <rect class="gd-optional" x="112" y="26" width="104" height="44" rx="6"/>\n'
    + drawn_text(164, 52, "Hub, optional", "middle")
    + '        <rect class="gd-ours" x="240" y="26" width="64" height="44" rx="6"/>\n'
    + drawn_text(272, 52, "Camera", "middle"),
    "A camera alone plugs straight in. A hub is for sharing the port with a box; make it a"
    " powered one.",
)

WEBCAM_DRAWING = guide_drawing(
    "webcam",
    104,
    "A webcam on the printer's USB, its pictures kept on the printer, and a camera on the network"
    " asked by its snapshot address if one is chosen",
    '        <rect class="gd-ours" x="16" y="30" width="78" height="30" rx="15"/>\n'
    '        <circle class="gd-part" cx="55" cy="45" r="9"/>\n'
    '        <path class="gd-line" d="M55 60 L55 72"/>\n'
    '        <rect class="gd-line" x="40" y="72" width="30" height="5" rx="2"/>\n'
    + drawn_text(55, 96, "Webcam", "middle")
    + '        <path class="gd-cable" d="M94 45 C108 45 108 48 120 48"/>\n'
    '        <rect class="gd-part" x="120" y="20" width="84" height="56" rx="6"/>\n'
    + drawn_text(162, 52, "Printer", "middle")
    + drawn_text(162, 96, "Pictures kept here", "middle")
    + '        <path class="gd-leader" d="M204 48 L236 48"/>\n'
    '        <rect class="gd-optional" x="236" y="26" width="72" height="44" rx="6"/>\n'
    + drawn_text(272, 45, "Network", "middle")
    + drawn_text(272, 60, "camera", "middle")
    + drawn_text(272, 96, "Optional", "middle"),
    "The webcam plugs into the printer's USB. A camera on the network is asked by its snapshot"
    " address instead, chosen under the outputs.",
)
