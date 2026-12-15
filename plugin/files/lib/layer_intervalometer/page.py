# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The plugin's one page, laid out as mockup D (DESIGN.md section 10, 2026-11-29): cards on a
wide screen, one column on a phone. The look is `page_style.py`.

Every URL it emits is relative. nginx publishes the plugin under a prefix, strips it before
proxying, and never tells the service what it was, so an absolute path here would send the reader
to the printer's dashboard while testing perfectly against the service port.

The page itself is not guarded, so a browser that is not logged in gets a page that says so
rather than a bare 401. What it shows about the box and the print it fetches from `./status`,
its test shot button posts to `./test-shot`, its settings are read from and saved to
`./settings`, and its timer buttons post to `./timer/start` and `./timer/stop`; nginx guards all
of them. Each card's markup sits with the script that fills it: `page_print_view.py`,
`page_box_view.py`, `page_faults_view.py` (since 0.0.27), `page_settings_view.py`,
`page_next_step_view.py` and `page_timer_view.py`,
and the guides are `page_guide_view.py`;
`page_script.py` ties them together.
"""

from __future__ import annotations

import html
from string import Template

from layer_intervalometer.page_box_view import BOX_CARD
from layer_intervalometer.page_faults_view import FAULTS_CARD
from layer_intervalometer.page_guide_view import GUIDES_CARD
from layer_intervalometer.page_next_step_view import NEXT_CARD
from layer_intervalometer.page_picture_view import WHOLE_PICTURE_CARD
from layer_intervalometer.page_print_view import NOW_CARD
from layer_intervalometer.page_prints_view import PRINTS_CARD
from layer_intervalometer.page_script import page_script
from layer_intervalometer.page_settings_view import PLAN_CARD
from layer_intervalometer.page_style import PAGE_STYLE
from layer_intervalometer.page_timer_view import TIMER_CARD
from layer_intervalometer.page_webcam_folder_view import WEBCAM_FOLDER_CARD

PAGE_TITLE = "Layer Intervalometer"

# What this version does, in the words the page shows. Kept as a constant so the test that guards
# the page against promising more, or less, than it does has its points to hold it to. Since 0.6.0
# a list of short points rather than one paragraph (his call, 2026-12-11).
WHAT_IT_DOES = (
    "Every print gets a picture each new layer, every few layers, or every few seconds, as you"
    " choose.",
    "The empty bed at layer 0 is one of them, and one more is taken when the print is over,"
    " however it ended.",
    "Pictures are taken while Take pictures is switched on and a box, a camera on USB or a"
    " ticked webcam is found. Take pictures starts switched off.",
    "A free-running timer takes pictures whether a print runs or not, for as long as you let it.",
    "It reads how the print is going and sends the printer no commands: it changes nothing on"
    " it.",
)

# Nothing comes back from the camera through any output, so "sent" is all it can ever report.
SENT_MEANS = (
    "Sent means the box passed the press on: the phone was sent the key, the cable's lines were "
    "closed, the infrared light sent the release. Whether the camera took the picture, only the "
    "camera can show."
)

HELP_CARD = Template("""<details class="card fold help">
  <summary><h2>Help and diagnostics</h2></summary>
  <ul class="points">
$what_it_does  </ul>
  <p class="hint">$sent_means</p>
  <h3>Serial devices on this printer</h3>
  <ul id="serial-devices" class="rows"></ul>
  <p><a href="./health">Health check</a></p>
</details>
""")

PAGE_TEMPLATE = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title</title>
<style>
$style</style>
</head>
<body>
<header class="top">
  <div class="title-row">
    <h1>$title</h1>
    <span class="chip">$version</span>
    <span id="pictures-pill" class="pill idle">Asking...</span>
  </div>
  <div class="actions">
    <label class="switch"><input id="take-pictures" type="checkbox" disabled><span
      class="track"></span><span>Take pictures</span></label>
    <button id="test-shot" class="btn primary shutter" type="button" disabled>Test shot</button>
  </div>
  <p id="state-line" class="state-line">Asking the service...</p>
  <p id="pictures-result" class="hint" aria-live="polite"></p>
  <p id="test-shot-result" class="hint" aria-live="polite"></p>
</header>
<main class="cards">
$cards</main>
<footer><p class="hint">Version $version is installed and running.</p></footer>
<script>
$script</script>
</body>
</html>
""")


def render_status_page(version: str) -> str:
    """The page as HTML, with the version it was asked to show."""
    points = "".join(f"    <li>{html.escape(point)}</li>\n" for point in WHAT_IT_DOES)
    help_card = HELP_CARD.substitute(what_it_does=points, sent_means=html.escape(SENT_MEANS))
    cards = (
        NOW_CARD + BOX_CARD + WHOLE_PICTURE_CARD + PLAN_CARD + NEXT_CARD + PRINTS_CARD
        + TIMER_CARD + WEBCAM_FOLDER_CARD + FAULTS_CARD + GUIDES_CARD + help_card
    )
    return PAGE_TEMPLATE.substitute(
        title=html.escape(PAGE_TITLE),
        version=html.escape(version),
        style=PAGE_STYLE,
        cards=cards,
        script=page_script(),
    )
