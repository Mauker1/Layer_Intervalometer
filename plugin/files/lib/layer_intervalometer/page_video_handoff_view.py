# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Make the video from a folder of webcam pictures (since 0.7.3, his call of 2026-12-14).

The video tool cannot run from the printer (it needs an https page for the browser's encoder), so
"Make the video" opens it on his site in a new tab and hands the folder over from this tab to that
one with `postMessage`. Nothing is uploaded: the pictures go from the printer to this tab, as a
Download does, and from here to the tool's tab inside the browser.

The talk, in order (the tool's `video-tool/printer_handoff.mjs`, kinds spelled the same, a test
holds the two together): the tool says it is ready; this page sends a start (the folder and how
many pictures), then each picture read from `./webcam/picture` (its name and its bytes, handed
over rather than copied), then an end. It listens only to the tab it opened, from the tool's own
origin, and sends only to that origin, so if that tab has gone elsewhere the pictures go nowhere.

One folder at a time; a tool that does not say it is ready in time, a tab closed on the way, or a
picture the printer cannot read ends it, said on the line under the folders.

Function declarations only, placed inside the page script's own scope; `makeVideoOf` is called
by the folder's button (`page_webcam_view.py`).
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

from layer_intervalometer.page_prints_view import VIDEO_TOOL_ADDRESS

OPENED_BY_PRINTER = "#from-printer"
HANDOFF_KINDS = {
    "ready": "layer-intervalometer/video-tool-ready",
    "start": "layer-intervalometer/pictures-start",
    "picture": "layer-intervalometer/picture",
    "end": "layer-intervalometer/pictures-end",
}
READY_WAIT_MS = 30000


def video_tool_origin() -> str:
    address = urlsplit(VIDEO_TOOL_ADDRESS)
    return f"{address.scheme}://{address.netloc}"


VIDEO_HANDOFF_TEMPLATE = """  var VIDEO_TOOL_OPENING = __opening__;
  var VIDEO_TOOL_ORIGIN = __origin__;
  var HANDOFF_KINDS = __kinds__;
  var videoHandoff = null;
  var HANDOFF_READ = { cache: "no-store", credentials: "same-origin" };
  function setVideoLine(text) {
    var line = document.getElementById("webcam-video-line");
    line.textContent = text;
    line.hidden = text === "";
  }
  function handoffIsRunning() {
    return videoHandoff !== null;
  }
  function makeVideoOf(folderName) {
    if (handoffIsRunning()) { return; }
    var tool = window.open(VIDEO_TOOL_OPENING, "_blank");
    if (!tool) {
      setVideoLine("The browser kept the video tool from opening: allow pop-ups for this page, "
        + "or Download the folder and drop it into the tool.");
      return;
    }
    videoHandoff = { folder: folderName, tool: tool, sending: false };
    videoHandoff.waiting = setTimeout(function () {
      endHandoff("The video tool did not answer. It needs this computer online once, to open; "
        + "or Download the folder and drop it into the tool.");
    }, __ready_wait_ms__);
    setVideoLine("Opening the video tool for " + folderName + ".");
    redrawWebcamFolders();
  }
  function endHandoff(text) {
    if (videoHandoff) { clearTimeout(videoHandoff.waiting); }
    videoHandoff = null;
    setVideoLine(text);
    redrawWebcamFolders();
  }
  function redrawWebcamFolders() {
    if (lastStatus) { listWebcamFolders(lastStatus.webcam, isUnderway(lastStatus.print)); }
  }
  function isToolReady(event) {
    return handoffIsRunning() && !videoHandoff.sending && event.source === videoHandoff.tool
      && event.origin === VIDEO_TOOL_ORIGIN && Boolean(event.data)
      && event.data.kind === HANDOFF_KINDS.ready;
  }
  function sendToTool(message, handedOver) {
    if (videoHandoff.tool.closed) { throw new Error("the video tool's tab was closed"); }
    videoHandoff.tool.postMessage(message, VIDEO_TOOL_ORIGIN, handedOver || []);
  }
  function pictureAddress(folderName, fileName) {
    return "./webcam/picture?folder=" + encodeURIComponent(folderName)
      + "&file=" + encodeURIComponent(fileName);
  }
  function pictureBytes(response) {
    if (!response.ok) { throw new Error(refusedText(response)); }
    return response.arrayBuffer();
  }
  function sendPicturesFrom(names, place) {
    if (place >= names.length) { return Promise.resolve(); }
    var folderName = videoHandoff.folder;
    return fetch(pictureAddress(folderName, names[place]), HANDOFF_READ)
      .then(pictureBytes)
      .then(function (bytes) {
        sendToTool({ kind: HANDOFF_KINDS.picture, name: names[place], bytes: bytes }, [bytes]);
        setVideoLine("Handing " + folderName + " to the video tool: " + (place + 1) + " of "
          + names.length + " pictures.");
        return sendPicturesFrom(names, place + 1);
      });
  }
  function sendFolder() {
    var folderName = videoHandoff.folder;
    var count = 0;
    fetch("./webcam/pictures?folder=" + encodeURIComponent(folderName), HANDOFF_READ)
      .then(jsonOf)
      .then(function (answer) {
        var names = answer.pictures || [];
        if (names.length === 0) { throw new Error("the folder has no pictures"); }
        count = names.length;
        sendToTool({ kind: HANDOFF_KINDS.start, folder: folderName, count: count });
        return sendPicturesFrom(names, 0);
      })
      .then(function () {
        sendToTool({ kind: HANDOFF_KINDS.end });
        endHandoff("Handed " + count + " pictures of " + folderName
          + " to the video tool, in its tab.");
      })
      .catch(function (problem) {
        endHandoff("Handing the pictures over stopped: " + problem.message);
      });
  }
  function takeToolReady(event) {
    if (!isToolReady(event)) { return; }
    clearTimeout(videoHandoff.waiting);
    videoHandoff.sending = true;
    sendFolder();
  }
  function startVideoHandoff() {
    window.addEventListener("message", takeToolReady);
  }
"""


def video_handoff_script() -> str:
    """The script part, with the tool's address, its origin and the talk's kinds written in."""
    filled = {
        "__opening__": json.dumps(VIDEO_TOOL_ADDRESS + OPENED_BY_PRINTER),
        "__origin__": json.dumps(video_tool_origin()),
        "__kinds__": json.dumps(HANDOFF_KINDS),
        "__ready_wait_ms__": str(READY_WAIT_MS),
    }
    script = VIDEO_HANDOFF_TEMPLATE
    for placeholder, value in filled.items():
        script = script.replace(placeholder, value)
    return script
