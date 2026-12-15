# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A folder of webcam pictures, seen on the page (since 0.7.3, his ask of 2026-12-14).

Each folder on the Recent prints card has a View. It opens a card across the page, as the whole
picture does (`page_picture_view.py`), with the folder's pictures as small tiles in the order
taken, each opening whole in a new tab. The list of names is read once from `./webcam/pictures`;
each tile is the picture itself from `./webcam/picture`, scaled by the browser and loaded only as
it scrolls into sight, so a 450-picture folder costs only what is looked at. The printer makes no
small copies: the plugin is standard library only, and the printer has a print to run.

The card is drawn when View is pressed and not with every `/status` read, so the pictures are not
fetched again every few seconds; it closes by itself when its folder is deleted.

Function declarations only, placed inside the page script's own scope, after the webcam's view and
Make the video (`pictureAddress` and `WEBCAM_READ` are theirs).
"""

from __future__ import annotations

WEBCAM_FOLDER_CARD = """<section id="webcam-folder-card" class="card whole" hidden>
  <div class="card-head"><h2 id="webcam-folder-title">Webcam pictures</h2><button
    id="close-webcam-folder" class="btn" type="button">Close</button></div>
  <p id="webcam-folder-caption" class="hint"></p>
  <ul id="webcam-folder-pictures" class="picture-grid"></ul>
</section>
"""

WEBCAM_FOLDER_VIEW_SCRIPT = """  var viewedFolder = null;
  function pictureTile(folderName, fileName) {
    var item = document.createElement("li");
    var link = document.createElement("a");
    link.href = pictureAddress(folderName, fileName);
    link.target = "_blank";
    link.rel = "noopener";
    var tile = document.createElement("img");
    tile.loading = "lazy";
    tile.decoding = "async";
    tile.alt = fileName;
    tile.src = pictureAddress(folderName, fileName);
    var caption = document.createElement("span");
    caption.textContent = fileName;
    link.append(tile);
    item.append(link, caption);
    return item;
  }
  function showFolderPictures(folderName, names) {
    if (viewedFolder !== folderName) { return; }
    setText("webcam-folder-caption", countText(names.length, "picture", "pictures")
      + ", in the order taken. Each opens whole in a new "
      + "tab.");
    var grid = document.getElementById("webcam-folder-pictures");
    grid.replaceChildren.apply(grid, names.map(function (fileName) {
      return pictureTile(folderName, fileName);
    }));
  }
  function viewWebcamFolder(folderName) {
    viewedFolder = folderName;
    setText("webcam-folder-title", folderName);
    setText("webcam-folder-caption", "Reading the list of pictures.");
    document.getElementById("webcam-folder-pictures").replaceChildren();
    var card = document.getElementById("webcam-folder-card");
    card.hidden = false;
    card.scrollIntoView({ behavior: "smooth", block: "start" });
    fetch("./webcam/pictures?folder=" + encodeURIComponent(folderName), WEBCAM_READ)
      .then(jsonOf)
      .then(function (answer) { showFolderPictures(folderName, answer.pictures || []); })
      .catch(function (problem) { setText("webcam-folder-caption", problem.message); });
  }
  function closeWebcamFolder() {
    viewedFolder = null;
    document.getElementById("webcam-folder-card").hidden = true;
    document.getElementById("webcam-folder-pictures").replaceChildren();
  }
  function closeFolderIfGone(folders) {
    if (viewedFolder === null) { return; }
    var listed = folders.some(function (folder) { return folder.folder === viewedFolder; });
    if (!listed) { closeWebcamFolder(); }
  }
  function startWebcamFolderView() {
    document.getElementById("close-webcam-folder").addEventListener("click", closeWebcamFolder);
  }
"""
