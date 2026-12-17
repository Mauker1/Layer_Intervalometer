# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The webcam on the page (since 0.7.0, his calls of 2026-12-14, DESIGN.md section 4.11).

Laid out as the camera on USB is, so it reads the same:

- **A row of the box card**, `Webcam`, its label's dot giving its state: the webcam's name and
  node, or the program streaming it and where its pictures come from, or the address chosen. One
  hint at most: what to do next.
- **Where its pictures come from**, under the outputs and saved with them: the webcam itself, one
  of the snapshot addresses Moonraker lists (read once when the page opens, `/webcam/sources`),
  or an address typed. The setting is `webcam_snapshot_url`; empty is the webcam itself. Since
  0.8.0 also a UniFi Protect camera or a camera Home Assistant knows (`page_console_view.py`,
  `network_camera_kind` "protect" or "home_assistant").
- **Its latest picture** in the print card's picture row, as the camera on USB's small picture
  is, when no USB camera companion is found (`page_picture_view.py`).
- **Its pictures, a folder per print**, on the Recent prints card: each with its count and size,
  Make the video (since 0.7.3: the video tool opens in a new tab and is handed the folder,
  `page_video_handoff_view.py`), View (since 0.7.3, `page_webcam_folder_view.py`), a zip to
  download, and Delete, which asks once more before it deletes (refused during a print). Above
  them, since 0.7.3, what they take on the printer and the disk left; below, Clear all, which
  deletes every folder and asks once more too. Since 0.8.0 (his call of 2026-12-15) that second
  ask lasts a few seconds: unpressed, the button goes back to its first words, so a stray press
  much later is a first press again. Asking for one of them forgets the other's ask.

The webcam is ticked under "What fires on each shot" before it takes pictures: it writes them to
the printer's disk (`webcam` in `outputs_on`, `output_choice.py`).

Function declarations only, placed inside the page script's own scope; `startWebcam` is called
once when the script starts, and `showWebcam` with every `/status` read. All of a webcam's name
and a folder's name is written as text.
"""

from __future__ import annotations

from layer_intervalometer.page_console_view import CONSOLE_FIELDS

WEBCAM_ROW = """  <div id="webcam-row" class="device-row" hidden><span id="webcam-label"
    class="pill idle">Webcam</span><div>
    <p id="webcam-state"></p>
    <p id="webcam-hint" class="hint"></p>
  </div></div>
"""

WEBCAM_SOURCE_ROW = """  <div id="webcam-source-part" class="webcam-source" hidden>
  <p><label>Webcam pictures from <select id="webcam-source-choice">
    <option value="">the webcam on the printer's USB</option>
    <option value="typed">an address of my own</option>
    <option value="protect">a UniFi Protect camera</option>
    <option value="home_assistant">a camera in Home Assistant</option>
  </select></label></p>
  <p id="webcam-address-row" hidden><label>Snapshot address <input id="webcam-snapshot-url"
    type="text" placeholder="/webcam/?action=snapshot" spellcheck="false"></label></p>
""" + CONSOLE_FIELDS + """  <p id="webcam-address-hint" class="hint">A snapshot address is asked
    for each picture, and the webcam is not opened: use it for a camera on your network, or for
    the program that streams the webcam.</p>
  </div>
"""

WEBCAM_PICTURES_PART = """  <div id="webcam-pictures-part" hidden>
  <h3>Webcam pictures</h3>
  <p id="webcam-storage" class="hint"></p>
  <ul id="webcam-folders" class="rows"></ul>
  <p id="webcam-video-line" class="sentence" hidden></p>
  <div class="buttons"><button id="webcam-clear-all" class="btn"
    type="button">Clear all</button></div>
  <p class="hint">Kept on the printer, a folder per print. Make the video opens the video tool in
    a new tab and hands it the folder, with nothing uploaded; or Download it as a zip. Delete it
    when you have the video.</p>
  </div>
"""

WEBCAM_VIEW_SCRIPT = """  var webcamSources = null;
  var webcamSourceSettled = false;
  var webcamFolderAsked = null;
  var webcamClearAsked = false;
  var webcamAskTimer = null;
  var WEBCAM_ASK_LASTS_MS = 5000;
  var webcamResultText = {
    "no-webcam": "no webcam is plugged in, and no snapshot address is chosen",
    "webcam-busy": "another program streams the webcam: choose its snapshot address",
    "disk-full": "the printer's disk is nearly full, so the picture was not kept",
    "no-frame": "the webcam sent no picture in time",
    "snapshot-unreachable": "the snapshot address did not answer",
    "snapshot-not-jpeg": "the snapshot address did not send a JPEG picture",
    "protect-no-key": "no API key is set for the UniFi Protect console",
    "protect-no-camera": "no UniFi Protect camera is chosen",
    "protect-key-refused": "the UniFi Protect console refused the API key",
    "protect-certificate": "the console's certificate was refused: tick The console uses its "
      + "own certificate",
    "home-assistant-no-token": "no access token is set for Home Assistant",
    "home-assistant-no-camera": "no Home Assistant camera is chosen",
    "home-assistant-token-refused": "Home Assistant refused the access token",
    "home-assistant-certificate": "Home Assistant's certificate was refused: tick Home Assistant "
      + "uses its own certificate",
    "home-assistant-not-json": "the address did not answer as Home Assistant does: check it",
    "home-assistant-unreachable": "Home Assistant did not answer at that address: check it, and "
      + "that the printer can reach it",
    "home-assistant-not-https": "that address does not speak https: if Home Assistant opens "
      + "with http:// in a browser, start the address with http://",
    "protect-unreachable": "the UniFi Protect console did not answer at that address: check it, "
      + "and that the printer can reach it",
    "protect-not-https": "that address does not speak https: check the console's address"
  };
  function webcamIsTicked() {
    return (savedSettings.outputs_on || []).indexOf("webcam") >= 0;
  }
  function webcamResultWords(result) {
    if (webcamResultText[result]) { return webcamResultText[result]; }
    if (result === "protect-http-500") {
      return "the UniFi Protect console could not get a picture from this camera (500): check "
        + "that it shows live in Protect";
    }
    if (result.indexOf("protect-http-") === 0) {
      return "the UniFi Protect console answered " + result.slice("protect-http-".length);
    }
    if (result === "home-assistant-http-404") {
      return "Home Assistant has no such camera (404): choose it again from the list";
    }
    if (result.indexOf("home-assistant-http-") === 0) {
      return "Home Assistant answered " + result.slice("home-assistant-http-".length);
    }
    if (result.indexOf("snapshot-http-") === 0) {
      return "the snapshot address answered " + result.slice("snapshot-http-".length);
    }
    return outputResultWords(result, "webcam");
  }
  function webcamSourceParts(webcam) {
    var first = webcam.webcams[0];
    var owner = webcam.owner;
    if (consoleIsInForce(webcam)) { return consoleRowParts(webcam); }
    if (webcam.snapshot_url) {
      return ["ok", "Pictures from " + webcam.snapshot_url + ".", ""];
    }
    if (!first) {
      return ["warn", "No webcam found.", "Plug it into the printer's USB, or choose a snapshot "
        + "address under the outputs."];
    }
    if (webcam.last_source === "busy" && owner && owner.snapshot_url) {
      return ["ok", first.name + ", streamed by " + owner.program + ": its pictures come from "
        + owner.snapshot_url + ".", "The picture is the size that program streams."];
    }
    if (webcam.last_source === "busy") {
      return ["warn", first.name + ", in use by " + (owner ? owner.program : "another program")
        + ".", "Choose its snapshot address under the outputs, or every shot is missed."];
    }
    return ["ok", first.name + ", plugged in at " + first.node + ".", ""];
  }
  function webcamRowParts(webcam) {
    var parts = webcamSourceParts(webcam);
    if (!webcamIsTicked()) {
      return [parts[0] === "ok" ? "idle" : parts[0], parts[1], "Tick Webcam under What fires "
        + "on each shot to take its pictures. They are kept on the printer."];
    }
    if (webcam.last_result && webcam.last_result !== "ok") {
      return ["warn", parts[1], "The last picture was missed: "
        + webcamResultWords(webcam.last_result) + "."];
    }
    if (parts[0] === "ok" && parkWaitIsTooShort(webcam)) {
      return ["warn", parts[1], parkWaitWords(webcam)];
    }
    return parts;
  }
  function webcamCanShoot(webcam) {
    var chosen = Boolean(webcam) && (Boolean(webcam.snapshot_url) || consoleIsInForce(webcam));
    return chosen || (Boolean(webcam) && webcam.webcams.length > 0);
  }
  function showWebcamRow(webcam) {
    var shown = Boolean(webcam) && (webcamCanShoot(webcam) || webcamIsTicked());
    document.getElementById("webcam-row").hidden = !shown;
    document.getElementById("webcam-source-part").hidden = !webcam;
    if (!shown) { return; }
    var parts = webcamRowParts(webcam);
    showLabel("webcam-label", parts[0]);
    setText("webcam-state", parts[1]);
    setText("webcam-hint", parts[2]);
  }
  function countText(number, one, many) {
    return number === 1 ? "1 " + one : number + " " + many;
  }
  function sizeText(bytes) {
    if (bytes >= 1073741824) { return (bytes / 1073741824).toFixed(1) + " GB"; }
    if (bytes >= 1048576) { return (bytes / 1048576).toFixed(1) + " MB"; }
    return Math.max(1, Math.round(bytes / 1024)) + " KB";
  }
  function folderItem(folder, printing) {
    var item = document.createElement("li");
    var words = document.createElement("p");
    var count = countText(folder.pictures, "picture", "pictures");
    words.textContent = folder.folder + ": " + count + ", " + sizeText(folder.bytes) + ".";
    var buttons = document.createElement("div");
    buttons.className = "buttons";
    var makeVideo = document.createElement("button");
    makeVideo.className = "btn primary";
    makeVideo.type = "button";
    makeVideo.textContent = "Make the video";
    makeVideo.disabled = handoffIsRunning();
    makeVideo.addEventListener("click", function () { makeVideoOf(folder.folder); });
    var view = document.createElement("button");
    view.className = "btn";
    view.type = "button";
    view.textContent = "View";
    view.addEventListener("click", function () { viewWebcamFolder(folder.folder); });
    var download = document.createElement("a");
    download.className = "btn";
    download.textContent = "Download";
    download.href = "./webcam/download?folder=" + encodeURIComponent(folder.folder);
    var remove = document.createElement("button");
    remove.className = "btn";
    remove.type = "button";
    remove.disabled = printing;
    var asked = webcamFolderAsked === folder.folder;
    remove.textContent = asked ? "Delete " + count + " for good" : "Delete";
    remove.addEventListener("click", function () { deleteWebcamFolder(folder.folder); });
    buttons.append(makeVideo, view, download, remove);
    item.append(words, buttons);
    return item;
  }
  function listWebcamFolders(webcam, printing) {
    var folders = webcam ? webcam.folders : [];
    document.getElementById("webcam-pictures-part").hidden = folders.length === 0;
    var list = document.getElementById("webcam-folders");
    list.replaceChildren.apply(list, folders.map(function (folder) {
      return folderItem(folder, printing);
    }));
    showWebcamStorage(webcam, folders, printing);
    closeFolderIfGone(folders);
  }
  function storageText(webcam, folders) {
    var pictures = folders.reduce(function (sum, folder) { return sum + folder.pictures; }, 0);
    var bytes = folders.reduce(function (sum, folder) { return sum + folder.bytes; }, 0);
    var counted = countText(folders.length, "folder", "folders") + ", "
      + countText(pictures, "picture", "pictures") + ", " + sizeText(bytes);
    var left = typeof webcam.free_bytes === "number"
      ? "; " + sizeText(webcam.free_bytes) + " left on its disk." : ".";
    return "On the printer: " + counted + left;
  }
  function showWebcamStorage(webcam, folders, printing) {
    if (!webcam || folders.length === 0) { webcamClearAsked = false; return; }
    setText("webcam-storage", storageText(webcam, folders));
    var clearAll = document.getElementById("webcam-clear-all");
    clearAll.disabled = printing;
    clearAll.textContent = webcamClearAsked
      ? "Delete all " + countText(folders.length, "folder", "folders") + " for good"
      : "Clear all";
  }
  function askWebcamOnceMore(folderName, clearAll) {
    clearTimeout(webcamAskTimer);
    webcamFolderAsked = folderName;
    webcamClearAsked = clearAll;
    if (folderName !== null || clearAll) {
      webcamAskTimer = setTimeout(function () { askWebcamOnceMore(null, false); },
        WEBCAM_ASK_LASTS_MS);
    }
    redrawWebcamFolders();
  }
  function clearAllWebcamFolders() {
    if (!webcamClearAsked) {
      askWebcamOnceMore(null, true);
      return;
    }
    askWebcamOnceMore(null, false);
    fetch("./webcam/delete-all", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    })
      .then(jsonOf)
      .then(function () { refresh(); })
      .catch(function (problem) { setText("state-line", problem.message); });
  }
  function deleteWebcamFolder(folderName) {
    if (webcamFolderAsked !== folderName) {
      askWebcamOnceMore(folderName, false);
      return;
    }
    askWebcamOnceMore(null, false);
    fetch("./webcam/delete", {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder: folderName })
    })
      .then(jsonOf)
      .then(function () { refresh(); })
      .catch(function (problem) { setText("state-line", problem.message); });
  }
  function showWebcam(status) {
    if (!webcamSourceSettled && settingsAreRead && webcamSources !== null) {
      webcamSourceSettled = true;
      settleWebcamSource();
    }
    showConsole(status.webcam);
    showWebcamRow(status.webcam);
    listWebcamFolders(status.webcam, isUnderway(status.print));
  }
  function sourceOption(source) {
    var option = document.createElement("option");
    option.value = source.snapshot_url;
    option.textContent = source.name + "'s snapshot (" + source.snapshot_url + ")";
    return option;
  }
  function settleWebcamSource() {
    var address = fieldOf("webcam_snapshot_url").value;
    var choice = document.getElementById("webcam-source-choice");
    var listed = webcamSources.some(function (source) { return source.snapshot_url === address; });
    choice.value = address === "" || listed ? address : "typed";
    if (consoleIsChosen()) { choice.value = fieldOf("network_camera_kind").value; }
    document.getElementById("webcam-address-row").hidden = choice.value !== "typed";
    showConsolePart();
  }
  function chooseWebcamSource() {
    var choice = document.getElementById("webcam-source-choice").value;
    var isConsole = Boolean(CONSOLE_KINDS[choice]);
    var kindBefore = fieldOf("network_camera_kind").value;
    fieldOf("network_camera_kind").value = isConsole ? choice : "";
    if (choice !== "typed") { fieldOf("webcam_snapshot_url").value = isConsole ? "" : choice; }
    if (isConsole && kindBefore !== choice) {
      fieldOf("network_camera_id").value = "";
      consoleKindChanged();
    }
    document.getElementById("webcam-address-row").hidden = choice !== "typed";
    showConsolePart();
    if (isConsole && !consoleListRead && consoleCanBeListed()) { readConsoleCameras(); }
    fieldOf("webcam_snapshot_url").dispatchEvent(new Event("input", { bubbles: true }));
    fieldOf("network_camera_kind").dispatchEvent(new Event("input", { bubbles: true }));
    fieldOf("network_camera_id").dispatchEvent(new Event("input", { bubbles: true }));
  }
  function loadWebcamSources() {
    fetch("./webcam/sources", { cache: "no-store", credentials: "same-origin" })
      .then(jsonOf)
      .then(function (answer) {
        webcamSources = answer.sources || [];
        var choice = document.getElementById("webcam-source-choice");
        var typed = choice.querySelector('option[value="typed"]');
        webcamSources.forEach(function (source) {
          choice.insertBefore(sourceOption(source), typed);
        });
      })
      .catch(function () { webcamSources = []; });
  }
  function startWebcam() {
    document.getElementById("webcam-source-choice").addEventListener("change", chooseWebcamSource);
    document.getElementById("webcam-clear-all").addEventListener("click", clearAllWebcamFolders);
    loadWebcamSources();
  }
"""
