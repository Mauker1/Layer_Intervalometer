# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's guides: one folded card at the bottom, one folded section per topic (his call,
2026-11-29). The camera tips are written here once and reached from three places: browsing, the
"No" to "did your camera take it?", and a missed shot's warning (`page_next_step_view.py`).

Every section is about one way of firing, or one moment, never one camera: the page cannot know
which camera, or how many, are on the other end. Markup only; `page_guide_links.py` opens a
section when a link asks.

Since 0.6.0 (his call, 2026-12-11) the page's guides say what to do, and leave which camera or
servo it was measured on to `TESTED_HARDWARE.md` and the full guide, which each section links to.
An aside that helps is a sentence of its own rather than a parenthesis inside another, so a step
reads straight through.

Since 0.4.2 (his calls, 2026-12-09) every way of firing has the same four parts, in the order
someone does them: what you need, set it up, check it, and if it does not fire, each problem led
by the page's own words for it. Each ends with links to the full guide's section and to the
tested hardware (`TESTED_HARDWARE.md`), which the page no longer lists itself. Parked pictures and
the U1's own timelapse have sections of their own. Links out are plain links: the page works with
no internet, and a link loads nothing until followed.

Since 0.6.2 (his call, 2026-12-12) seven sections carry a drawing, between what you need and how
to set it up: the five ways of firing (`page_guide_firing_drawings.py`), parked pictures and layer
numbers (`page_guide_print_drawings.py`). Since 0.7.1 the webcam has its section and drawing too,
the sixth way of firing.
"""

from __future__ import annotations

from dataclasses import dataclass

from layer_intervalometer.page_guide_firing_drawings import (
    CABLE_DRAWING,
    INFRARED_DRAWING,
    PHONE_DRAWING,
    SERVO_DRAWING,
    USB_DRAWING,
    WEBCAM_DRAWING,
)
from layer_intervalometer.page_guide_print_drawings import LAYER_DRAWING, PARKED_DRAWING

REPOSITORY_FILES = "https://github.com/Mauker1/Layer_Intervalometer/blob/main/"
GUIDE_ADDRESS = REPOSITORY_FILES + "GUIDE.md"
TESTED_HARDWARE_ADDRESS = REPOSITORY_FILES + "TESTED_HARDWARE.md"


def link_out(address: str, text: str) -> str:
    return f'<a href="{address}" target="_blank" rel="noopener">{text}</a>'


def more_links(guide_anchor: str, guide_section: str, hardware_anchor: str) -> str:
    """The closing line of a section: the full guide's section, and the hardware tried."""
    guide = link_out(f"{GUIDE_ADDRESS}#{guide_anchor}", f"the guide's section {guide_section}")
    hardware = link_out(f"{TESTED_HARDWARE_ADDRESS}#{hardware_anchor}", "what has been tested")
    return f'    <p class="hint">More: {guide}, and {hardware}.</p>\n'


def items(tag: str, lines: list[str]) -> str:
    listed = "".join(f"      <li>{line}</li>\n" for line in lines)
    css_class = ' class="steps"' if tag == "ol" else ""
    return f"    <{tag}{css_class}>\n{listed}    </{tag}>\n"


@dataclass(frozen=True)
class FiringGuide:
    """One way of firing, in the four parts every one of them has (0.4.2)."""

    name: str
    title: str
    need: str
    steps: list[str]
    check: str
    problems: list[str]
    more: str
    drawing: str

    def html(self) -> str:
        return (
            f'  <details id="guide-{self.name}" class="guide-section"><summary>{self.title}'
            "</summary>\n"
            f"    <h3>What you need</h3>\n    <p>{self.need}</p>\n"
            f"{self.drawing}"
            f"    <h3>Set it up</h3>\n{items('ol', self.steps)}"
            f"    <h3>Check it</h3>\n    <p>{self.check}</p>\n"
            f"    <h3>If it does not fire</h3>\n{items('ul', self.problems)}"
            f"{self.more}  </details>\n"
        )


FIRST_SETUP = (
    """  <details id="guide-first-setup" class="guide-section"><summary>First setup</summary>
    <ol class="steps">
      <li>Plug in what fires the camera: a box on the printer's USB, directly or through a
        powered hub, a camera on the printer's USB with the USB camera companion, or both. The
        box card says what it found within a few seconds.</li>
      <li>Connect each camera the way that suits it: the shutter cable, infrared, a servo on its
        own button, a phone over Bluetooth, or USB. Each has its guide below. Untick under "What
        fires on each shot" the ways you do not use, so they are not counted as misses.</li>
      <li>Set each camera as "Before each print" says.</li>
      <li>Press Test shot, look at the camera, and answer the "Next step" card.</li>
      <li>To keep the head out of the pictures, set up "Parked pictures" once, in the slicer.</li>
      <li>Choose the plan, switch Take pictures on, and print.</li>
    </ol>
    <div class="buttons"><button id="setup-again" class="btn" type="button">Go through setup
      again</button><span id="setup-again-result" class="hint" aria-live="polite"></span></div>
    <p class="hint">For a new camera or a new box: the page asks for a test shot and your answer
      again.</p>
  </details>
"""
)

SHUTTER_CABLE = FiringGuide(
    "cable",
    "Shutter cable",
    "A box, and a shutter release cable with your camera's plug on one end and a 2.5 mm stereo"
    " plug on the other.",
    [
        "Plug the cable into the box's socket and into the camera, both pushed fully home. Some"
        " cameras have a 2.5 mm port and take a plain stereo cable; others need their maker's own"
        " plug.",
        'Keep "Shutter cable" ticked under "What fires on each shot".',
    ],
    'Press Test shot. "Shutter cable: sent" means the box closed the circuit: focus first, for'
    " 0.2 s, then the shutter. Focus also wakes a sleeping camera.",
    [
        "<q>sent</q>, but no picture: a plug not fully home, or the camera off or in a menu. On"
        " autofocus a camera may wait for focus before it fires: try manual focus.",
        "<q>this box does not have it</q>: this box's board has no cable output.",
    ],
    more_links("71-shutter-cable", "7.1", "cameras"),
    CABLE_DRAWING,
).html()

INFRARED = FiringGuide(
    "infrared",
    "Infrared",
    "A box with the infrared light, and a camera with an infrared receiver.",
    [
        "Put the camera on its remote release mode, and set the time it stays there to its"
        " longest: it leaves remote mode when no shot comes for a while.",
        "Aim the box's light at the camera's front or rear receiver, within about 4 m.",
        'Keep "Infrared light" ticked, and under "Infrared firing order" tick your camera\'s'
        " code. Ticked codes are sent in that order.",
    ],
    'Press Test shot. "infrared (nikon): sent" means the code was sent; only the camera shows'
    " whether it saw it.",
    [
        "<q>sent</q>, but no picture: the camera left remote mode, or the light does not reach the"
        " receiver. Each shot starts the camera's wait again, and a cable plugged in as well"
        " brings remote mode back.",
        "Only Nikon's code has been tried on a camera. Canon's, Pentax's and Sony's are sent the"
        " same way but not yet tried on one, and many Canon bodies have no receiver: if yours does"
        " not fire, tell us which camera it is.",
        "<q>the infrared light was still sending when the box answered</q>: tick only your"
        " camera's code.",
    ],
    more_links("72-infrared", "7.2", "cameras"),
    INFRARED_DRAWING,
).html()

SERVO = FiringGuide(
    "servo",
    "Servo",
    "A box with the servo header, a small hobby servo on a mount by the camera's shutter button,"
    " and a powered USB hub. The servo runs from the printer's USB, and on a U1 with no powered"
    " hub it made the box restart on a shot.",
    [
        "Plug the servo into the box's servo header: signal, 5 V, ground.",
        "Mount it so its arm rests just off the shutter button.",
        'Tick "Servo" under "What fires on each shot": it stays off until ticked, as the box'
        " cannot tell whether a servo is plugged in.",
    ],
    "Press Test shot. The arm turns about 45 degrees to one side, holds for 0.2 s, and comes back"
    ' to the middle: see which side it turns. "Servo: sent" means the arm pressed and came back.'
    " A shot takes about a second this way.",
    [
        "<q>sent</q>, but no picture: the arm does not reach the button, or the mount flexes. On"
        " autofocus a camera may wait for focus first: try manual focus.",
        "The box restarts when the servo moves: not enough power. Use a powered hub.",
    ],
    more_links("73-servo", "7.3", "boxes"),
    SERVO_DRAWING,
).html()

PHONE = FiringGuide(
    "phone",
    "Phone over Bluetooth",
    "A box with Bluetooth, and an Android phone or an iPhone with its camera app.",
    [
        'Pair once: in the phone\'s Bluetooth settings, choose "Layer shutter" and the box\'s own'
        " letters, the name the box card shows. It reconnects by itself after that.",
        "One phone at a time. Keep its camera app open and in front: the box presses volume up,"
        " which most camera apps take as the shutter.",
        'Keep "Phone over Bluetooth" ticked. If you do not use a phone, untick it: each print'
        " counts every output on its own, and an unused phone would count as a miss on every"
        " shot.",
    ],
    'Press Test shot. "Phone over Bluetooth: sent" means the phone was sent the key; only the'
    " phone shows whether its camera app took the picture.",
    [
        "<q>no phone is connected to the box</q>: none was at that moment. Open the phone's"
        " Bluetooth and its camera app.",
        "<q>a phone is connected, but the link is not encrypted yet</q>: wait a moment, or pair"
        " again.",
        'To pair a different phone, or before giving the box away, press "Forget paired phones"'
        " on the box card, then remove the box from the old phone's Bluetooth list.",
    ],
    more_links("74-phone-over-bluetooth", "7.4", "phones"),
    PHONE_DRAWING,
).html()

CAMERA_ON_USB = FiringGuide(
    "usb",
    "Camera on USB",
    "No box: the USB camera companion, layer-intervalometer-usb, from the Bespok3d store or the"
    " standalone install on a U1, and a camera that can be fired over USB.",
    [
        "Install the companion, plug the camera into the printer's USB, and switch it on. If it"
        " asks which USB mode, choose PTP or PC.",
        "Set the lens to manual focus, and the camera's auto power off to its longest. The card"
        " must be in, have room, and not be locked: the pictures stay on it.",
        'Keep "Camera on USB" ticked under "What fires on each shot". With a box as well, both'
        " fire on every shot; untick it to fire only the box.",
    ],
    'The box card names the camera once the companion has it open. Then press Test shot. "USB'
    ' camera: sent" means the camera took the trigger; through CHDK, that it saved the picture.'
    " The print card's small picture then shows what it took.",
    [
        "<q>no camera is connected to the printer by USB</q>: the camera is off, asleep, or not in"
        " PTP mode, or its cable is out.",
        "<q>the camera on USB has no card</q>: the camera kept the picture in its own memory, where"
        " it is lost. Put the card back in. The first shot after a card goes missing still counts"
        " as sent: the camera says where it saved only after the shot is answered.",
        "<q>this camera does not take a picture when asked over USB (gphoto2-6)</q>: use a box."
        " Many Canon compacts take it through CHDK: start the camera from its CHDK card.",
        "<q>the camera had not confirmed the shot</q>: check its card before trying again. A"
        " camera through CHDK takes about 6 s a shot: set the park wait to match.",
    ],
    more_links("75-a-camera-on-the-printers-usb-with-no-box", "7.5", "cameras"),
    USB_DRAWING,
).html()

WEBCAM = FiringGuide(
    "webcam",
    "Webcam",
    "A USB webcam, as most are (UVC). Nothing to install: Layer Intervalometer reads it itself.",
    [
        "Plug the webcam into the printer's USB. On a U1 with Camera HW Accel, plug it in before"
        " switching the printer on: HW Accel starts its stream for a webcam only at boot.",
        'Tick "Webcam" under "What fires on each shot", then Save the outputs. It takes no'
        " pictures until ticked: they are kept on the printer, about 300 KB each.",
        'Leave "Webcam pictures from" on the webcam on the printer\'s USB. Choose a snapshot'
        " there only for a camera on your network, or when the box card says another program"
        " streams the webcam. For a UniFi Protect camera, choose it there, give the console's"
        " address, set its API key (made in Protect's settings, under Integrations), pick the"
        " camera, then Save the outputs. For a camera in Home Assistant, the same with Home"
        " Assistant's address as you open it, port included, and a long-lived access token made"
        " on your Home Assistant profile, under Security.",
    ],
    "The box card's Webcam row names the webcam, or the program streaming it. Press Test shot:"
    ' "webcam: sent" means its picture was kept, and the print card shows it. Recent prints'
    " lists each folder, to download as a zip and delete when you have it.",
    [
        "<q>no webcam is plugged in, and no snapshot address is chosen</q>: check its cable. A"
        " webcam plugged in shows on the box card within a few seconds.",
        "<q>another program streams the webcam: choose its snapshot address</q>: the box card"
        ' names the program. Choose its snapshot under "Webcam pictures from".',
        "<q>the printer's disk is nearly full, so the picture was not kept</q>: download the"
        " folders you want under Recent prints, then delete them.",
        "<q>the snapshot address did not answer</q>: check the address, and that whatever serves"
        " it is running.",
        "<q>the UniFi Protect console refused the API key</q>: make a new key in Protect, then"
        " Replace it. <q>the console's certificate was refused</q>: tick The console uses its own"
        " certificate.",
        "A Protect camera's pictures are smaller than it records: the console refuses a full HD"
        " snapshot for some cameras (a G3 Instant gives 640 x 360, third-party cameras their"
        " normal snapshot), and the Webcam row says so with the size. A G4 Bullet gives its"
        " whole picture.",
        "<q>that address does not speak https</q>: Home Assistant usually answers plain http,"
        " on port 8123 or, on newer installs, with no port: start its address with http://.",
        "<q>Home Assistant refused the access token</q>: make a new one on your profile, then"
        " Replace it. <q>Home Assistant has no such camera (404)</q>: the camera was renamed or"
        " removed there; choose it again from the list.",
        "<q>The last picture took 2.5 s to come back, longer than the head waits at the"
        " park</q>: raise the park's wait to the seconds it says.",
        "<q>the UniFi Protect console could not get a picture from this camera (500)</q>: the"
        " console itself has no picture of it; check that it shows live in Protect. Some"
        " third-party cameras adopted into Protect give none.",
        "The picture is smaller than the webcam can take: it comes from the stream of the program"
        " that holds the webcam. Raise that stream's resolution (crowsnest's, for one).",
    ],
    more_links("76-a-webcam-since-plugin-070", "7.6", "webcams"),
    WEBCAM_DRAWING,
).html()

PARKED_PICTURES = (
    """  <details id="guide-parking" class="guide-section"><summary>Parked pictures</summary>
    <h3>What you need</h3>
    <p>The park macro, layer-intervalometer-park: from the Bespok3d store, or the standalone
      install's park question answered yes. Installing it restarts Klipper once.</p>
"""
    + PARKED_DRAWING
    + """    <h3>Set it up</h3>
    <ol class="steps">
      <li>In the slicer's printer settings, in "Timelapse G-code", the one line
        <code>LI_PARK_SHOT LAYER={layer_num}</code>: the same line for Snapmaker Orca and
        mainline OrcaSlicer.</li>
      <li>For the finished print to be parked too, <code>LI_PARK_SHOT
        LAYER={total_layer_count}</code> at the very top of "Machine end G-code".</li>
      <li>In the settings of every filament in the print, under "Setting Overrides", set "Z hop
        type" to "Spiral". On "Slope", as in some stock profiles, the head passes over the print
        before it goes on. With a Z hop above about 5 mm, or a "Traveling angle" flatter than the
        usual 3 degrees, choose "back to the print first" on the plan card.</li>
      <li>Keep the print sequence "by layer", and slice again.</li>
      <li>On the plan card, switch on "Move the head out of the way for each picture". The spot
        is the back of the bed unless you type one; on a U1, X 135.5 and Y 267 keeps clear of the
        tool docks. The lift is 2 mm and the wait 1.5 s. After the picture the head goes straight
        on to where the next layer starts, or back to the print first if you choose. Changing
        them needs no reslice. Set the spot before the print: moved during one, it may count from
        the next.</li>
      <li>For a print in one colour, with no prime tower to catch the ooze, the guide has a tip: a
        sacrificial part.</li>
    </ol>
    <h3>Check it</h3>
    <p>On the first due layer the head lifts, goes to the spot, waits, and goes on (with a prime
      tower behind the part, straight to the tower). Each park
      adds a few seconds to the layer. With mainline OrcaSlicer the first parked picture shows the
      first layer printed: it calls the line after each layer, with none before the first.</p>
    <h3>If it does not park</h3>
    <ul>
      <li><q>the park macro is not on the printer</q>: install it.</li>
      <li><q>the print passed the layer without parking</q>: the line is not in "Timelapse
        G-code", or the file was sliced before you added it.</li>
      <li><q>the print ended without parking for its last picture</q>: the End G-code line is
        missing.</li>
      <li><q>the head parked and came back between two looks</q>: the printer was too busy to be
        asked in time, and that park had no picture.</li>
      <li>The camera fires with the head still moving: make the wait longer.</li>
    </ul>
"""
    + more_links("9-move-the-head-out-of-the-way-parked-pictures", "9", "slicers")
    + "  </details>\n"
)

BUILTIN_TIMELAPSE = (
    """  <details id="guide-builtin-timelapse" class="guide-section">
    <summary>The U1's own timelapse</summary>
    <h3>What you need</h3>
    <p>A Snapmaker U1, the park macro and this plugin, both 0.3.2 or newer, and parked pictures
      set up as above.</p>
    <h3>Set it up</h3>
    <ol class="steps">
      <li>In the slicer, take <code>TIMELAPSE_TAKE_FRAME</code> out of "Before layer change
        G-code": the park macro takes that frame now. Slice again.</li>
      <li>Switch Take pictures and parking on, even with no camera of your own.</li>
      <li>Start the print with the printer's own timelapse on.</li>
    </ol>
    <h3>Check it</h3>
    <p>The plan card says the head parks at every layer for its frames. It costs about 4.5 s a
      layer: 300 layers, about 23 minutes. To skip it for one print, switch parking off, or start
      the print with the printer's timelapse off; with parking off its frames are taken as
      before.</p>
    <h3>If it still jumps</h3>
    <ul>
      <li>The stock <code>TIMELAPSE_TAKE_FRAME</code> is still in "Before layer change G-code":
        its frame comes first and is not parked.</li>
      <li>The park macro is older than 0.3.2: the plan card says to update it.</li>
      <li>Before uninstalling the park macro, put the stock line back, take the
        <code>LI_PARK_SHOT</code> lines out, and slice again.</li>
    </ul>
"""
    + more_links("the-printers-own-timelapse-parked-too-snapmaker-u1", "9", "printers")
    + "  </details>\n"
)

LAYER_NUMBERS = (
    """  <details id="guide-layer-numbers" class="guide-section">
    <summary>Layer numbers</summary>
    <p>Pictures by layer need the slicer to tell the printer each new layer. Most Klipper printer
      profiles already do. If not, add to the slicer's layer change G-code, for example in Orca:
      <code>SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}</code>. Pictures by time do not
      need it.</p>
    <p>Which layers then get a picture is the plan card's choice:</p>
"""
    + LAYER_DRAWING
    + "  </details>\n"
)

BEFORE_EACH_PRINT = """  <details id="guide-before-each-print" class="guide-section">
    <summary>Before each print</summary>
    <ul>
      <li>Camera on, battery charged or on a mains adapter, a card in with room and not
        locked.</li>
      <li>Framing and focus set; manual focus is recommended.</li>
      <li>Picture review off, and auto power off at its longest, so the camera is awake and
        ready for every shot.</li>
      <li>For parked pictures, the file sliced with the park line.</li>
      <li>Take pictures on, the plan you want, and only the ways of firing you use ticked.</li>
    </ul>
  </details>
"""

TROUBLESHOOTING_LINK = link_out(
    f"{GUIDE_ADDRESS}#11-troubleshooting", "the guide's troubleshooting, section 11"
)
FULL_GUIDE_LINK = link_out(GUIDE_ADDRESS, "GUIDE.md")
TESTED_HARDWARE_LINK = link_out(TESTED_HARDWARE_ADDRESS, "tested hardware")

MISSED_SHOTS = (
    """  <details id="guide-missed-shots" class="guide-section">
    <summary>When shots are missed</summary>
    <ul>
      <li>The print card and each print in "Recent prints" count every way of firing on its
        own. A shot counts as sent when any of them fired it; one that missed while another
        fired shows in its own count, and under "Missed by one output" with its reason.</li>
      <li><q>no box was found</q> or <q>the box did not answer</q>: check its USB cable; unplug it
        and plug it in again.</li>
      <li>An output's own reason, such as <q>no phone is connected to the box</q> or <q>no camera
        is connected to the printer by USB</q>: see that output's guide.</li>
      <li><q>every output was switched off</q>: tick at least one under "What fires on each
        shot".</li>
      <li><q>a layer came and went between two looks</q>: layers shorter than a few seconds, or a
        minimum gap longer than a layer. Lower the gap, or take a picture every few layers.</li>
      <li>A picture taken without parking: see "Parked pictures".</li>
    </ul>
"""
    + f'    <p class="hint">More: {TROUBLESHOOTING_LINK}.</p>\n'
    + "  </details>\n"
)

GUIDES_CARD = (
    """<details id="guides" class="card guide">
  <summary><h2>Guides</h2></summary>
"""
    + f'  <p class="hint">The full guide, with pictures: {FULL_GUIDE_LINK}. Every camera, phone'
    + f" and printer tried so far: {TESTED_HARDWARE_LINK}.</p>\n"
    + FIRST_SETUP
    + SHUTTER_CABLE
    + INFRARED
    + SERVO
    + PHONE
    + CAMERA_ON_USB
    + WEBCAM
    + PARKED_PICTURES
    + BUILTIN_TIMELAPSE
    + LAYER_NUMBERS
    + BEFORE_EACH_PRINT
    + MISSED_SHOTS
    + "</details>\n"
)
