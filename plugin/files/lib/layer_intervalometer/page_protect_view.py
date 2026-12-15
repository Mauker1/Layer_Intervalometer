# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A UniFi Protect camera on the page (since 0.7.4), as his pick B of 2026-12-15 lays it out
(`li-0.7.4-patch/protect-source-mock.html`, DESIGN.md 4.12).

"Webcam pictures from" gets a third choice, a UniFi Protect camera. Its console's address, the
own certificate tick and the camera are settings like the snapshot address, saved with Save the
outputs (`network_camera_kind`, `_address`, `_own_certificate`, `_id`; the kind and the camera
are hidden fields the choices write into, as the snapshot address is). The key is apart: the page
only ever learns whether one is set, from `/status`, and shows "a key is set" with Replace and
Clear; Replace opens a field with its own Save key, posted at once to `./webcam/protect/key` and
emptied after. The camera list is read from the console through the service
(`./webcam/protect/cameras`, the address as typed, the key as saved), when the choice opens, after
a key is saved, and on Read the list again.

On the Webcam row: the camera and its console; a warning when no key is set, and when the camera
gives only Protect's normal snapshot, with why; the last picture's size, read from its header.

Function declarations only, inside the page script's scope; `startProtect` is called once when the
script starts, `showProtect` with every `/status` read. Camera names are written as text.
"""

from __future__ import annotations

PROTECT_FIELDS = """  <div id="protect-part" class="webcam-source" hidden>
  <input id="network-camera-kind" type="hidden">
  <input id="network-camera-id" type="hidden">
  <p><label>Console address <input id="network-camera-address" type="text"
    placeholder="https://192.168.1.1" spellcheck="false"></label></p>
  <div class="switch-rows"><label><input id="network-camera-own-certificate"
    type="checkbox"><span>The console uses its own certificate</span></label></div>
  <p>API key: <b id="protect-key-state">none set</b>. <button id="protect-key-replace"
    class="link-button" type="button">Set a key</button> <button id="protect-key-clear"
    class="link-button" type="button" hidden>Clear</button></p>
  <div id="protect-key-edit" class="webcam-source" hidden>
  <p><label>API key <input id="protect-key" type="password" autocomplete="off"
    spellcheck="false"></label></p>
  <div class="buttons"><button id="protect-key-save" class="btn" type="button">Save
    key</button><button id="protect-key-cancel" class="btn" type="button">Cancel</button><span
    id="protect-key-result" class="hint" aria-live="polite"></span></div>
  </div>
  <p><label>Camera <select id="protect-camera-choice"><option value="">Set a key to list the
    cameras</option></select></label> <button id="protect-cameras-read" class="link-button"
    type="button">Read the list again</button></p>
  <p id="protect-cameras-result" class="hint" aria-live="polite"></p>
  <p class="hint">A picture is asked of the console for each shot, in the best quality the camera
    gives. Make the API key in Protect's settings, under Integrations. It stays on the printer:
    it is never shown again.</p>
  </div>
"""

PROTECT_VIEW_SCRIPT = """  var PROTECT_KIND = "protect";
  var protectCameraNames = {};
  var protectListRead = false;
  var protectKeyIsSet = false;
  function protectIsChosen() {
    return fieldOf("network_camera_kind").value === PROTECT_KIND;
  }
  function showProtectPart() {
    document.getElementById("protect-part").hidden = !protectIsChosen();
    document.getElementById("webcam-address-hint").hidden = protectIsChosen();
  }
  function protectCanBeListed() {
    return protectKeyIsSet && fieldOf("network_camera_address").value !== "";
  }
  function showProtectKey(keySet) {
    protectKeyIsSet = keySet;
    setText("protect-key-state", keySet ? "a key is set" : "none set");
    setText("protect-key-replace", keySet ? "Replace" : "Set a key");
    document.getElementById("protect-key-clear").hidden = !keySet;
  }
  function openProtectKeyEdit(open) {
    document.getElementById("protect-key-edit").hidden = !open;
    document.getElementById("protect-key").value = "";
    setText("protect-key-result", "");
  }
  function postProtect(path, posted) {
    return fetch("./webcam/protect/" + path, {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(posted)
    }).then(jsonOf);
  }
  function saveProtectKey() {
    var typed = document.getElementById("protect-key").value;
    document.getElementById("protect-key").value = "";
    postProtect("key", { key: typed })
      .then(function (answer) {
        if (answer.error) {
          setText("protect-key-result", "Not saved: " + answer.error + ".");
          return;
        }
        openProtectKeyEdit(false);
        showProtectKey(answer.key_set);
        readProtectCameras();
      })
      .catch(function (problem) { setText("protect-key-result", problem.message); });
  }
  function clearProtectKey() {
    postProtect("key-clear", {})
      .then(function (answer) { showProtectKey(answer.key_set); })
      .catch(function (problem) { setText("protect-cameras-result", problem.message); });
  }
  function cameraOption(camera) {
    protectCameraNames[camera.id] = camera.name;
    var option = document.createElement("option");
    option.value = camera.id;
    option.textContent = camera.name;
    return option;
  }
  function fillProtectCameras(cameras) {
    var choice = document.getElementById("protect-camera-choice");
    var none = document.createElement("option");
    none.value = "";
    none.textContent = cameras.length ? "Choose a camera" : "The console lists no camera";
    protectCameraNames = {};
    choice.replaceChildren.apply(choice, [none].concat(cameras.map(cameraOption)));
    var saved = fieldOf("network_camera_id").value;
    choice.value = protectCameraNames[saved] ? saved : "";
  }
  function readProtectCameras() {
    protectListRead = true;
    var posted = {
      address: fieldOf("network_camera_address").value,
      own_certificate: fieldOf("network_camera_own_certificate").checked
    };
    setText("protect-cameras-result", "Asking the console...");
    postProtect("cameras", posted)
      .then(function (answer) {
        if (answer.error) { setText("protect-cameras-result", answer.error + "."); return; }
        if (answer.outcome !== "listed") {
          setText("protect-cameras-result", "No list: " + webcamResultWords(answer.outcome) + ".");
          return;
        }
        fillProtectCameras(answer.cameras);
        setText("protect-cameras-result", "");
        if (lastStatus) { showWebcamRow(lastStatus.webcam); }
      })
      .catch(function (problem) { setText("protect-cameras-result", problem.message); });
  }
  function chooseProtectCamera() {
    fieldOf("network_camera_id").value = document.getElementById("protect-camera-choice").value;
    fieldOf("network_camera_id").dispatchEvent(new Event("input", { bubbles: true }));
  }
  function protectRowParts(webcam) {
    var name = protectCameraNames[savedSettings.network_camera_id] || "a camera";
    var where = "UniFi Protect: " + name + ", from the console at "
      + savedSettings.network_camera_address + ".";
    if (!webcam.network_camera.key_set) {
      return ["warn", where, "Set the console's API key under the outputs."];
    }
    var size = webcam.last_size
      ? " (" + webcam.last_size[0] + " x " + webcam.last_size[1] + ")" : "";
    if (webcam.network_camera.small_only) {
      return ["warn", where, "The console refuses a full HD snapshot for this camera, so its "
        + "pictures are Protect's normal snapshot" + size + ". They are still taken."];
    }
    return ["ok", where, size ? "Last picture" + size + "." : ""];
  }
  function protectIsInForce(webcam) {
    return Boolean(webcam && webcam.network_camera && webcam.network_camera.chosen);
  }
  function showProtect(webcam) {
    var keySet = Boolean(webcam && webcam.network_camera && webcam.network_camera.key_set);
    showProtectKey(keySet);
    if (protectIsChosen() && !protectListRead && settingsAreRead && protectCanBeListed()) {
      readProtectCameras();
    }
  }
  function startProtect() {
    document.getElementById("protect-key-replace").addEventListener("click", function () {
      openProtectKeyEdit(true);
    });
    document.getElementById("protect-key-cancel").addEventListener("click", function () {
      openProtectKeyEdit(false);
    });
    document.getElementById("protect-key-save").addEventListener("click", saveProtectKey);
    document.getElementById("protect-key-clear").addEventListener("click", clearProtectKey);
    document.getElementById("protect-cameras-read").addEventListener("click", readProtectCameras);
    document.getElementById("protect-camera-choice").addEventListener("change",
      chooseProtectCamera);
  }
"""
