# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A camera's console on the page (since 0.8.0): a UniFi Protect camera, as his pick B of
2026-12-15 lays it out (`li-0.7.4-patch/protect-source-mock.html`, DESIGN.md 4.12), and a camera
Home Assistant knows, laid out the same way (his call, 2026-12-17).

"Webcam pictures from" offers both. The address, the own certificate tick and the camera are
settings like the snapshot address, saved with Save the outputs (`network_camera_kind`,
`_address`, `_own_certificate`, `_id`; the kind and the camera are hidden fields the choices write
into, as the snapshot address is). One set of fields serves both kinds: what changes with the kind
is in `CONSOLE_KINDS` (the words, and where the secret and the list are asked). The secret is
apart: Protect's API key or Home Assistant's access token. The page only ever learns whether one
is set, from `/status`, and shows "one is set" with Replace and Clear; Replace opens a field
with its own Save, posted at once to `./webcam/<kind's path>/key` and emptied after. The camera
list is read through the service (`./webcam/<kind's path>/cameras`, the address as typed, the
secret as saved), when the choice opens, after a secret is saved, and on Read the list again.

On the Webcam row: the camera and where it is asked; a warning when no secret is set, and when a
Protect camera gives only Protect's normal snapshot, with why; the last picture's size, read from
its header. For any source, a warning when the last picture took longer to come back than the
head waits at the park (his pick 1, 2026-12-17), with the wait to set.

Function declarations only, inside the page script's scope; `startConsole` is called once when the
script starts, `showConsole` with every `/status` read. Camera names are written as text.
"""

from __future__ import annotations

CONSOLE_FIELDS = """  <div id="console-part" class="webcam-source" hidden>
  <input id="network-camera-kind" type="hidden">
  <input id="network-camera-id" type="hidden">
  <p><label><span id="console-address-label">Console address</span> <input
    id="network-camera-address" type="text" placeholder="https://192.168.1.1"
    spellcheck="false"></label></p>
  <div class="switch-rows"><label><input id="network-camera-own-certificate"
    type="checkbox"><span id="console-certificate-label">The console uses its own
    certificate</span></label></div>
  <p><span id="console-secret-name">API key</span>: <b id="console-key-state">none set</b>.
    <button id="console-key-replace" class="link-button" type="button">Set one</button>
    <button id="console-key-clear" class="link-button" type="button" hidden>Clear</button></p>
  <div id="console-key-edit" class="webcam-source" hidden>
  <p><label><span id="console-secret-label">API key</span> <input id="console-key"
    type="password" autocomplete="off" spellcheck="false"></label></p>
  <div class="buttons"><button id="console-key-save" class="btn" type="button">Save
    key</button><button id="console-key-cancel" class="btn" type="button">Cancel</button><span
    id="console-key-result" class="hint" aria-live="polite"></span></div>
  </div>
  <p><label>Camera <select id="console-camera-choice"><option value="">Save a key or token to
    list the cameras</option></select></label> <button id="console-cameras-read" class="link-button"
    type="button">Read the list again</button></p>
  <p id="console-cameras-result" class="hint" aria-live="polite"></p>
  <p id="console-hint" class="hint"></p>
  </div>
"""

CONSOLE_VIEW_SCRIPT = """  var CONSOLE_KINDS = {
    protect: {
      path: "protect",
      product: "UniFi Protect",
      asked: "the console",
      address: "Console address",
      placeholder: "https://192.168.1.1",
      certificate: "The console uses its own certificate",
      secret: "API key",
      hint: "A picture is asked of the console for each shot, in the best quality the camera "
        + "gives. Make the API key in Protect's settings, under Integrations. It stays on the "
        + "printer: it is never shown again."
    },
    home_assistant: {
      path: "home-assistant",
      product: "Home Assistant",
      asked: "Home Assistant",
      address: "Home Assistant address",
      placeholder: "http://homeassistant.local:8123",
      certificate: "Home Assistant uses its own certificate",
      secret: "Access token",
      hint: "A picture is asked of Home Assistant for each shot. Give its address as you open it "
        + "in a browser, port included (8123, or none on newer installs). Make a long-lived "
        + "access token on your Home Assistant profile, under Security, ideally for a user that "
        + "is not an administrator. It stays on the printer: it is never shown again."
    }
  };
  var consoleCameraNames = {};
  var consoleListRead = false;
  var consoleKeyIsSet = false;
  function chosenConsole() {
    return CONSOLE_KINDS[fieldOf("network_camera_kind").value] || null;
  }
  function consoleIsChosen() {
    return chosenConsole() !== null;
  }
  function showConsoleWords(kind) {
    setText("console-address-label", kind.address);
    fieldOf("network_camera_address").placeholder = kind.placeholder;
    setText("console-certificate-label", kind.certificate);
    setText("console-secret-name", kind.secret);
    setText("console-secret-label", kind.secret);
    setText("console-hint", kind.hint);
  }
  function showConsolePart() {
    var kind = chosenConsole();
    document.getElementById("console-part").hidden = kind === null;
    document.getElementById("webcam-address-hint").hidden = kind !== null;
    if (kind) { showConsoleWords(kind); }
  }
  function consoleCanBeListed() {
    return consoleKeyIsSet && fieldOf("network_camera_address").value !== "";
  }
  function showConsoleKey(keySet) {
    consoleKeyIsSet = keySet;
    setText("console-key-state", keySet ? "one is set" : "none set");
    setText("console-key-replace", keySet ? "Replace" : "Set one");
    document.getElementById("console-key-clear").hidden = !keySet;
  }
  function openConsoleKeyEdit(open) {
    document.getElementById("console-key-edit").hidden = !open;
    document.getElementById("console-key").value = "";
    setText("console-key-result", "");
  }
  function postConsole(path, posted) {
    return fetch("./webcam/" + chosenConsole().path + "/" + path, {
      method: "POST",
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(posted)
    }).then(jsonOf);
  }
  function saveConsoleKey() {
    var typed = document.getElementById("console-key").value;
    document.getElementById("console-key").value = "";
    postConsole("key", { key: typed })
      .then(function (answer) {
        if (answer.error) {
          setText("console-key-result", "Not saved: " + answer.error + ".");
          return;
        }
        openConsoleKeyEdit(false);
        showConsoleKey(answer.key_set);
        readConsoleCameras();
      })
      .catch(function (problem) { setText("console-key-result", problem.message); });
  }
  function clearConsoleKey() {
    postConsole("key-clear", {})
      .then(function (answer) { showConsoleKey(answer.key_set); })
      .catch(function (problem) { setText("console-cameras-result", problem.message); });
  }
  function cameraOption(camera) {
    consoleCameraNames[camera.id] = camera.name;
    var option = document.createElement("option");
    option.value = camera.id;
    option.textContent = camera.name;
    return option;
  }
  function fillConsoleCameras(cameras) {
    var choice = document.getElementById("console-camera-choice");
    var none = document.createElement("option");
    none.value = "";
    none.textContent = cameras.length ? "Choose a camera" : "No camera is listed";
    consoleCameraNames = {};
    choice.replaceChildren.apply(choice, [none].concat(cameras.map(cameraOption)));
    var saved = fieldOf("network_camera_id").value;
    choice.value = consoleCameraNames[saved] ? saved : "";
  }
  function readConsoleCameras() {
    consoleListRead = true;
    var posted = {
      address: fieldOf("network_camera_address").value,
      own_certificate: fieldOf("network_camera_own_certificate").checked
    };
    setText("console-cameras-result", "Asking " + chosenConsole().asked + "...");
    postConsole("cameras", posted)
      .then(function (answer) {
        if (answer.error) { setText("console-cameras-result", answer.error + "."); return; }
        if (answer.outcome !== "listed") {
          setText("console-cameras-result", "No list: " + webcamResultWords(answer.outcome) + ".");
          return;
        }
        fillConsoleCameras(answer.cameras);
        setText("console-cameras-result", "");
        if (lastStatus) { showWebcamRow(lastStatus.webcam); }
      })
      .catch(function (problem) { setText("console-cameras-result", problem.message); });
  }
  function consoleKindChanged() {
    consoleListRead = false;
    fillConsoleCameras([]);
    setText("console-cameras-result", "");
    openConsoleKeyEdit(false);
    if (lastStatus) { showConsoleKey(consoleKeyIsSetFor(lastStatus.webcam)); }
  }
  function chooseConsoleCamera() {
    fieldOf("network_camera_id").value = document.getElementById("console-camera-choice").value;
    fieldOf("network_camera_id").dispatchEvent(new Event("input", { bubbles: true }));
  }
  function consoleRowParts(webcam) {
    var kind = CONSOLE_KINDS[savedSettings.network_camera_kind] || CONSOLE_KINDS.protect;
    var name = consoleCameraNames[savedSettings.network_camera_id] || "a camera";
    var where = kind.product + ": " + name + ", from " + kind.asked + " at "
      + savedSettings.network_camera_address + ".";
    if (!webcam.network_camera.key_set) {
      return ["warn", where, "Set the " + kind.secret.toLowerCase() + " under the outputs."];
    }
    var size = webcam.last_size
      ? " (" + webcam.last_size[0] + " x " + webcam.last_size[1] + ")" : "";
    if (webcam.network_camera.small_only) {
      return ["warn", where, "The console refuses a full HD snapshot for this camera, so its "
        + "pictures are Protect's normal snapshot" + size + ". They are still taken."];
    }
    return ["ok", where, size ? "Last picture" + size + "." : ""];
  }
  function consoleIsInForce(webcam) {
    return Boolean(webcam && webcam.network_camera && webcam.network_camera.chosen);
  }
  function parkWaitIsTooShort(webcam) {
    return Boolean(savedSettings.park_for_shots) && typeof webcam.last_answer_s === "number"
      && webcam.last_answer_s > savedSettings.park_dwell_s;
  }
  function parkWaitWords(webcam) {
    var wait = Math.min(10, Math.ceil((webcam.last_answer_s + 0.5) * 2) / 2);
    return "The last picture took " + webcam.last_answer_s.toFixed(1) + " s to come back, longer "
      + "than the head waits at the park (" + savedSettings.park_dwell_s + " s), so the head may "
      + "have left before it was taken. Set the park's wait to at least " + wait + " seconds.";
  }
  function consoleKeyIsSetFor(webcam) {
    var keys = (webcam && webcam.console_keys) || {};
    return Boolean(keys[fieldOf("network_camera_kind").value]);
  }
  function showConsole(webcam) {
    showConsoleKey(consoleKeyIsSetFor(webcam));
    if (consoleIsChosen() && !consoleListRead && settingsAreRead && consoleCanBeListed()) {
      readConsoleCameras();
    }
  }
  function startConsole() {
    document.getElementById("console-key-replace").addEventListener("click", function () {
      openConsoleKeyEdit(true);
    });
    document.getElementById("console-key-cancel").addEventListener("click", function () {
      openConsoleKeyEdit(false);
    });
    document.getElementById("console-key-save").addEventListener("click", saveConsoleKey);
    document.getElementById("console-key-clear").addEventListener("click", clearConsoleKey);
    document.getElementById("console-cameras-read").addEventListener("click", readConsoleCameras);
    document.getElementById("console-camera-choice").addEventListener("change",
      chooseConsoleCamera);
  }
"""
