# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The "Latest picture" card (since 0.5.0): what a camera on USB last took, shown on the page.

Shown only while the USB camera companion is found: a box has no way to send a picture back.
The thumbnail of every new picture appears by itself, during a print too, small but enough to
see that the head was out of the way; "Show the whole picture" asks for the latest shot's whole
JPEG, for framing the bed before a print, and is refused during one (`server.py`). Each picture
is read again only when the shot it came from changes, so the page does not pull the same file
every few seconds (`latest_picture.py`; his call, 2026-12-10, the tester's ask of 2026-12-08).

Function declarations only, placed inside the page script's own scope; `startPicture` is called
once when the script starts, and `showLatestPicture` with every `/status` read.
"""

from __future__ import annotations

PICTURE_CARD = """<section id="picture-card" class="card picture" hidden>
  <h2>Latest picture</h2>
  <p id="thumbnail-caption" class="hint">No picture yet: take a test shot.</p>
  <img id="latest-thumbnail" class="thumbnail" alt="The latest picture, small" hidden>
  <div class="buttons"><button id="fetch-picture" class="btn" type="button">Show the whole
    picture</button><span id="fetch-picture-result" class="hint" aria-live="polite"></span></div>
  <p class="hint">The small picture comes by itself after each shot. The whole picture is read
    off the camera's card when you ask, between prints only: it takes the camera a few seconds.
    A camera saving RAW alone has no JPEG to show.</p>
  <a id="whole-picture-link" href="./latest-picture/picture.jpg" target="_blank" rel="noopener"
    hidden><img id="whole-picture" class="whole-picture" alt="The latest picture, whole"></a>
  <p id="picture-caption" class="hint"></p>
</section>
"""

PICTURE_VIEW_SCRIPT = """  var pictureShown = { thumbnail: null, picture: null };
  var pictureResultText = {
    "saved": "",
    "printing": "Not during a print: the camera is busy taking its pictures.",
    "no-box": "The USB camera companion is not found right now.",
    "no-camera": "No camera is open: plug it in and switch it on.",
    "no-picture": "No picture yet since the camera was opened, or its file is still coming: "
      + "take a test shot, then try again in a few seconds.",
    "raw-only": "The latest picture is RAW only: set the camera to save a JPEG too.",
    "busy": "The camera is busy with a shot: try again in a moment.",
    "not-supported": "This USB camera companion is older than 0.3.0: update it."
  };
  function pictureCaption(kept, words) {
    if (!kept) { return ""; }
    var when = new Date(kept.at * 1000).toLocaleTimeString();
    var shot = kept.shot === null ? "" : "shot " + kept.shot + ", ";
    return words + ": " + shot + kept.file + ", " + when + ".";
  }
  function showKeptPicture(kind, imageId, kept) {
    var image = document.getElementById(imageId);
    image.hidden = !kept;
    if (!kept || pictureShown[kind] === kept.at) { return; }
    pictureShown[kind] = kept.at;
    image.src = "./latest-picture/" + kind + ".jpg?at=" + encodeURIComponent(kept.at);
  }
  function showLatestPicture(status) {
    var companion = status.usb_camera;
    var card = document.getElementById("picture-card");
    card.hidden = !(companion && companion.state === "found");
    if (card.hidden) { return; }
    var kept = status.latest_picture || {};
    showKeptPicture("thumbnail", "latest-thumbnail", kept.thumbnail);
    showKeptPicture("picture", "whole-picture", kept.picture);
    document.getElementById("whole-picture-link").hidden = !kept.picture;
    setText("thumbnail-caption", kept.thumbnail
      ? pictureCaption(kept.thumbnail, "Small, from the camera")
      : "No picture yet: take a test shot.");
    setText("picture-caption", pictureCaption(kept.picture, "Whole picture"));
    document.getElementById("fetch-picture").disabled = isUnderway(status.print);
  }
  function fetchedText(answer) {
    if (answer.outcome in pictureResultText) { return pictureResultText[answer.outcome]; }
    return "The camera could not send it (" + answer.outcome + ").";
  }
  function fetchPicture() {
    var button = document.getElementById("fetch-picture");
    button.disabled = true;
    setText("fetch-picture-result", "Reading it off the card...");
    fetch("./latest-picture/fetch", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function (answer) {
        setText("fetch-picture-result", fetchedText(answer));
        refresh();
      })
      .catch(function (problem) { setText("fetch-picture-result", problem.message); })
      .finally(function () { button.disabled = false; });
  }
  function startPicture() {
    document.getElementById("fetch-picture").addEventListener("click", fetchPicture);
  }
"""
