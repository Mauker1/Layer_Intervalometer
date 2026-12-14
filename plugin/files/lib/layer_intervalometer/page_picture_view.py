# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a camera on USB last took, on the page (since 0.5.0).

Shown only while the USB camera companion is found: a box has no way to send a picture back.
The thumbnail of every new picture appears by itself, during a print too, small but enough to
see that the head was out of the way; "Show the whole picture" asks for the latest shot's whole
JPEG, for framing the bed before a print, and is refused during one (`server.py`). Each picture
is read again only when the shot it came from changes, so the page does not pull the same file
every few seconds (`latest_picture.py`; his call, 2026-12-10, the tester's ask of 2026-12-08).

Since 0.6.0 (his calls, 2026-12-11) the small picture is a row of the print card, under its
counts, rather than a card of its own: the two go together. The whole picture opens in a card of
its own across the page, under the print and box cards, when "Show the whole picture" has read
it, and its Close button hides it again until the next one is asked for. A whole picture kept
from before the page was opened is not shown until asked for.

Since 0.6.3 a small picture older than the latest shot the camera took is said to be one, once
that shot is some seconds old (`last_shot` in the companion's report, `box_watch.py`): a tester's
picture stayed at his print's first shot while 22 were taken, and the page did not say so
(2026-12-13). Why the camera did not send it is in the companion's log.

Since 0.6.4 a camera that sends no pictures says so in the row's place (companion 0.4.2's
`sends-pictures`, `companion_camera.py`): a camera on CHDK, whose pictures the camera library
cannot read after the first. The row keeps its place and its caption; the small picture, the
notice, the button and the hint give way to one line saying the pictures are on the camera's card.

Since 0.7.0, unless the USB camera companion has a camera open, the row shows the webcam's
latest picture instead (`page_webcam_view.py`; his report, 2026-12-14: with the companion
installed and no camera, the webcam's test shot showed nothing). It is kept on the printer whole,
so it is shown at the row's size, with no button: the whole picture is the one kept.

Function declarations only, placed inside the page script's own scope; `startPicture` is called
once when the script starts, and `showLatestPicture` with every `/status` read.
"""

from __future__ import annotations

PICTURE_ROW = """  <div id="picture-row" class="picture-row" hidden>
    <img id="latest-thumbnail" class="thumbnail" alt="The latest picture, small" hidden>
    <div class="picture-side">
      <p id="thumbnail-caption" class="hint">No picture yet: take a test shot.</p>
      <p id="thumbnail-behind" class="notice" hidden></p>
      <div id="picture-actions" class="buttons"><button id="fetch-picture" class="btn"
        type="button">Show the whole picture</button><span id="fetch-picture-result" class="hint"
        aria-live="polite"></span></div>
      <p id="picture-hint" class="hint">The small picture comes by itself after each shot. The
        whole picture is read off the camera's card when you ask, between prints only, and takes a
        few seconds. A camera saving RAW alone has no JPEG to show.</p>
    </div>
  </div>
"""

WHOLE_PICTURE_CARD = """<section id="whole-picture-card" class="card whole" hidden>
  <div class="card-head"><h2>Whole picture</h2><button id="close-picture" class="btn"
    type="button">Close</button></div>
  <p id="picture-caption" class="hint"></p>
  <a id="whole-picture-link" href="./latest-picture/picture.jpg" target="_blank" rel="noopener"><img
    id="whole-picture" class="whole-picture" alt="The latest picture, whole"></a>
</section>
"""

PICTURE_VIEW_SCRIPT = """  var pictureShown = { thumbnail: null, picture: null, webcam: null };
  // Seconds a shot may take to send its small picture before the one shown counts as behind.
  var THUMBNAIL_WAIT_S = 20;
  var wholePictureWanted = false;
  // Why a camera sends no pictures to the page, as the companion says (`sends-pictures`).
  var noPicturesText = {
    "chdk-no-pictures": "This camera runs CHDK, which cannot send its pictures over USB here. "
      + "Every picture is on the camera's card as usual."
  };
  var pictureResultText = {
    "saved": "",
    "printing": "Not during a print: the camera is busy taking its pictures.",
    "no-box": "The USB camera companion is not found right now.",
    "no-camera": "No camera is open: plug it in and switch it on.",
    "no-picture": "No picture yet since the camera was opened, or its file is still coming: "
      + "take a test shot, then try again in a few seconds.",
    "raw-only": "The latest picture is RAW only: set the camera to save a JPEG too.",
    "busy": "The camera is busy with a shot: try again in a moment.",
    "not-supported": "This USB camera companion is older than 0.3.0: update it.",
    "chdk-no-pictures": noPicturesText["chdk-no-pictures"]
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
  function thumbnailBehindText(lastShot, thumbnail) {
    if (!lastShot || !thumbnail || thumbnail.shot === null) { return ""; }
    if (thumbnail.shot >= lastShot.shot || lastShot.seconds_ago < THUMBNAIL_WAIT_S) { return ""; }
    return "The camera took shot " + lastShot.shot + " but has not sent its small picture: this "
      + "one is from shot " + thumbnail.shot + ". The USB camera companion's log says why.";
  }
  function keptSinceCleared(status) {
    var cleared = status.print_card_cleared_at || 0;
    var kept = status.latest_picture || {};
    var since = {};
    Object.keys(kept).forEach(function (kind) {
      if (kept[kind].at >= cleared) { since[kind] = kept[kind]; }
    });
    return since;
  }
  function noPicturesReason(companion) {
    var camera = companion.camera;
    if (!camera || !camera.present) { return ""; }
    return noPicturesText[camera.pictures] || "";
  }
  function showPicturesSent(sent) {
    ["picture-actions", "picture-hint"].forEach(function (id) {
      document.getElementById(id).hidden = !sent;
    });
    if (sent) { return; }
    document.getElementById("latest-thumbnail").hidden = true;
    document.getElementById("thumbnail-behind").hidden = true;
    document.getElementById("whole-picture-card").hidden = true;
  }
  function showLatestPicture(status) {
    var companion = status.usb_camera;
    var row = document.getElementById("picture-row");
    var wholeCard = document.getElementById("whole-picture-card");
    var webcamLatest = status.webcam ? status.webcam.latest : null;
    if (webcamLatest && !cameraOnUsbIsOpen(companion)) {
      showWebcamPicture(status, row, wholeCard);
      return;
    }
    row.hidden = !(companion && companion.state === "found");
    if (row.hidden) { wholeCard.hidden = true; return; }
    var noPictures = noPicturesReason(companion);
    showPicturesSent(noPictures === "");
    if (noPictures !== "") { setText("thumbnail-caption", noPictures); return; }
    var kept = keptSinceCleared(status);
    showKeptPicture("thumbnail", "latest-thumbnail", kept.thumbnail);
    setText("thumbnail-caption", kept.thumbnail
      ? pictureCaption(kept.thumbnail, "Small, from the camera")
      : "No picture yet: take a test shot.");
    var behind = thumbnailBehindText(companion.last_shot, kept.thumbnail);
    document.getElementById("thumbnail-behind").hidden = behind === "";
    setText("thumbnail-behind", behind);
    document.getElementById("fetch-picture").disabled = isUnderway(status.print);
    wholeCard.hidden = !(wholePictureWanted && kept.picture);
    if (wholeCard.hidden) { return; }
    showKeptPicture("picture", "whole-picture", kept.picture);
    setText("picture-caption", pictureCaption(kept.picture, "Off the camera's card"));
  }
  function cameraOnUsbIsOpen(companion) {
    return Boolean(companion) && companion.state === "found" && Boolean(companion.camera)
      && Boolean(companion.camera.present);
  }
  function showWebcamPicture(status, row, wholeCard) {
    var latest = status.webcam ? status.webcam.latest : null;
    wholeCard.hidden = true;
    row.hidden = !latest || latest.at < (status.print_card_cleared_at || 0);
    if (row.hidden) { return; }
    showPicturesSent(false);
    var image = document.getElementById("latest-thumbnail");
    image.hidden = false;
    if (pictureShown.webcam !== latest.at) {
      pictureShown.webcam = latest.at;
      image.src = "./webcam/latest.jpg?at=" + encodeURIComponent(latest.at);
    }
    setText("thumbnail-caption", pictureCaption(
      { shot: latest.shot, file: latest.folder + "/" + latest.file, at: latest.at },
      "From the webcam"
    ));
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
        wholePictureWanted = answer.outcome === "saved" || wholePictureWanted;
        refresh();
      })
      .catch(function (problem) { setText("fetch-picture-result", problem.message); })
      .finally(function () { button.disabled = false; });
  }
  function closeWholePicture() {
    wholePictureWanted = false;
    document.getElementById("whole-picture-card").hidden = true;
  }
  function startPicture() {
    document.getElementById("fetch-picture").addEventListener("click", fetchPicture);
    document.getElementById("close-picture").addEventListener("click", closeWholePicture);
  }
"""
