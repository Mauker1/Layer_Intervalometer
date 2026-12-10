# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's guides: one folded card at the bottom, one folded section per topic (his call,
2026-11-29). The camera tips are written here once and reached from three places: browsing, the
"No" to "did your camera take it?", and a missed shot's warning (`page_next_step_view.py`).

Every section is about one way of firing, or one moment, never one camera: the page cannot know
which camera, or how many, are on the other end. What is said about a camera model is marked as
measured on that model. Markup only; `page_guide_links.py` opens a section when a link asks.
"""

from __future__ import annotations

# The full guide's section on a camera on USB, for what the page's own section leaves out. Linked,
# not served: the page works with no internet, and a link loads nothing until followed.
USB_GUIDE_ADDRESS = (
    "https://github.com/Mauker1/Layer_Intervalometer/blob/main/GUIDE.md"
    "#75-a-camera-on-the-printers-usb-with-no-box"
)

GUIDES_CARD = (
    """<details id="guides" class="card guide">
  <summary><h2>Guides</h2></summary>
  <details id="guide-first-setup" class="guide-section"><summary>First setup</summary>
    <ol class="steps">
      <li>Plug the box into the printer's USB, on its own or through a hub. The box card says
        "Box found" within a few seconds.</li>
      <li>Connect your camera, or cameras, by any way the box offers: the shutter cable,
        infrared, a servo on the camera's own button, or a phone over Bluetooth. Each has its
        guide below.</li>
      <li>Set each camera as "Before each print" says.</li>
      <li>Press Test shot, look at the camera, and answer the "Next step" card.</li>
      <li>Choose the plan, switch Take pictures on, and print.</li>
    </ol>
    <div class="buttons"><button id="setup-again" class="btn" type="button">Go through setup
      again</button><span id="setup-again-result" class="hint" aria-live="polite"></span></div>
    <p class="hint">For a new camera or a new box: the page asks for a test shot and your answer
      again.</p>
  </details>
  <details id="guide-cable" class="guide-section"><summary>Shutter cable</summary>
    <ul>
      <li>The box's socket is a 2.5 mm stereo jack: tip is the shutter, ring is focus.</li>
      <li>Use the cable end your camera takes. Some cameras have a 2.5 mm port and take a plain
        stereo cable; others need their maker's own plug.</li>
      <li>The box closes focus first, for 0.2 s, then the shutter. Focus also wakes a sleeping
        camera (measured on a Nikon D7000).</li>
      <li>Nothing fires? Check both plugs are pushed fully home, and the camera is on and not in a
        menu. On autofocus a camera may wait for focus before it fires: try manual focus.</li>
    </ul>
  </details>
  <details id="guide-infrared" class="guide-section"><summary>Infrared</summary>
    <ul>
      <li>The box sends the remote release codes ticked under "What fires on each shot", on the
        box card, in that order: Nikon's, Canon's, Pentax's and Sony's. Put the camera on its
        remote release mode.</li>
      <li>Only Nikon's code has been tried on a camera so far. Canon's, Pentax's and Sony's are
        sent the same way but not yet tried on one, and many Canon bodies have no infrared
        receiver: if yours does not fire, tell us which camera it is.</li>
      <li>Aim the light at the camera's infrared receiver, within about 4 m (a Nikon D7000 fired
        up to 3.8 m, front or rear receiver).</li>
      <li>The camera leaves remote mode when no shot comes for a while; each shot starts the wait
        again. Set that wait to its longest. With the cable plugged in as well, its focus line
        brings remote mode back.</li>
    </ul>
  </details>
  <details id="guide-servo" class="guide-section"><summary>Servo</summary>
    <ul>
      <li>For a camera with no cable socket and no infrared receiver: a small servo presses the
        camera's own shutter button.</li>
      <li>Plug a small hobby servo into the box's servo header (signal, 5 V, ground). It runs
        from the printer's USB, so keep it small and use a powered hub. An MG90S was tried.</li>
      <li>It fires only once you tick "Servo" under "What fires on each shot", on the box card:
        the box cannot tell whether a servo is plugged in.</li>
      <li>On each shot the arm turns about 45 degrees to one side, holds for 0.2 s, and comes
        back to the middle, where it rests. Mount the servo so its arm rests just off the button
        and that turn presses it fully. Take a test shot to see which side it turns.</li>
      <li>A shot takes about a second this way. Nothing fires? Check the arm reaches the button
        and the mount does not flex; try manual focus, as a camera on autofocus may wait for
        focus first.</li>
    </ul>
  </details>
  <details id="guide-phone" class="guide-section"><summary>Phone over Bluetooth</summary>
    <ul>
      <li>Pair once: in the phone's Bluetooth settings, choose "Layer shutter" and the box's own
        letters. It reconnects by itself after that.</li>
      <li>One phone at a time. Keep its camera app open and in front: the box presses volume
        up, which most camera apps take as the shutter.</li>
      <li>"No phone is connected" means none was at that moment. If you do not use a phone, it
        does not matter: a shot counts once any way of firing sent it.</li>
      <li>The box card says what the box's Bluetooth is doing, and the name it is listed under.
        To pair a different phone, or before giving the box away, press "Forget paired phones"
        there, then remove the box from the old phone's Bluetooth list.</li>
    </ul>
  </details>
  <details id="guide-usb" class="guide-section"><summary>Camera on USB</summary>
    <ul>
      <li>No box needed: install the USB camera companion, layer-intervalometer-usb, plug the
        camera into the printer's USB and switch it on (in its PTP or PC mode, if it asks). The
        companion comes from the Bespok3d store; the standalone install does not carry it yet.</li>
      <li>It fires on every shot, beside a box too, unless "Camera on USB" is unticked under
        "What fires on each shot". The page cannot tell whether a camera is plugged in until a
        shot: "no camera is connected" means none was found then.</li>
      <li>Set the lens to manual focus, and check the card is in, has room, and is not locked.
        The pictures stay on the camera's card.</li>
      <li>Not every camera can be fired over USB. "gphoto2-6" means this one does not take a
        picture when asked: use a box, or on many Canon compacts, CHDK (start the camera from
        its CHDK card). Measured: Nikon D7000 and D3100, Canon EOS 1000D, and a Canon PowerShot
        ELPH 170 IS with CHDK.</li>
      <li>Sent means the camera took the trigger; through CHDK, that it saved the picture.</li>
      <li>More, with every check step by step, in
        <a href=\""""
    + USB_GUIDE_ADDRESS
    + """" target="_blank" rel="noopener">the guide's
        section 7.5</a>.</li>
    </ul>
  </details>
  <details id="guide-layer-numbers" class="guide-section"><summary>Layer numbers</summary>
    <p>Pictures by layer need the slicer to tell the printer each new layer. Most Klipper printer
      profiles already do. If not, add to the slicer's layer change G-code, for example in Orca:
      <code>SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}</code>. Pictures by time do not
      need it.</p>
  </details>
  <details id="guide-before-each-print" class="guide-section"><summary>Before each print</summary>
    <ul>
      <li>Camera on, battery charged or on a mains adapter, a card with room.</li>
      <li>Framing and focus set; manual focus is recommended.</li>
      <li>Picture review off, so the camera is ready for the next shot.</li>
      <li>Take pictures on, and the plan you want.</li>
    </ul>
  </details>
  <details id="guide-missed-shots" class="guide-section"><summary>When shots are missed</summary>
    <ul>
      <li>"No box was found" or "the box did not answer": check its USB cable; unplug it and
        plug it in again.</li>
      <li>An output's reason, such as "no phone is connected to the box": see that output's
        guide. A shot is missed only when no way of firing sent it.</li>
      <li>"A layer came and went between two looks": layers shorter than a few seconds, or a
        minimum gap longer than a layer. Lower the gap, or take a picture every few layers.</li>
    </ul>
  </details>
</details>
"""
)
