# Layer Intervalometer: design

Draft 1, 2026-11-16, for Mauricio to read and correct. It was written before the repo existed and
moved here when it did. What is built so far is milestone 0 of section 9 (version 0.0.1: the
plugin installs, serves its page and answers its health check); everything else in this file is
still a plan.

Added 2026-11-17: desk research on the test camera, a Nikon D7000, is in
`hardware/nikon-d7000.md`. Sections 4.6, 4.8 and 6 were corrected from it, and section 8 gained
checks 7 to 13. None of it is measured. The same day the plain logic of the box firmware was
written under `firmware/` (sections 5, 6 and 9), and check 14 was added for the ESP32-S3 that is
on hand.

How to read it: a sentence marked **(measured)** comes from the printer, the Core's own prompt or
the multimeter. **(read)** comes from a repo or a vendor document. **(proposal)** is my design and
yours to change. Anything unmarked in sections 4 to 7 is a proposal.

## 1. The user stories

**First story, the one version 1 is built for.**

As somebody who owns a Klipper printer and a real camera (a DSLR, a mirrorless camera, an action
camera or a phone), I want the printer to press that camera's shutter once per layer through a
small box on a USB cable, so that I get a timelapse from my own camera without building a trigger
of my own.

**Second story, for later.** As somebody whose camera is reached over the network and not over a
cable (a camera behind Home Assistant, a script on a NAS, anything that can receive a web
request), I want the printer to call an address I choose once per layer, so that whatever sits
behind that address takes the picture, under the same settings page, the same shot rules and the
same shot record as the box.

**Third story, for later.** As somebody whose camera can be told to take a picture over its own
USB cable, I want to plug the camera into the printer's hub and have the printer release it once
per layer, so that I need no trigger box at all.

The second and third stories need no box. They are written down now so the first is not built in
a way that shuts them out; neither is part of version 1. Sections 4.7 and 4.8 say what they would
be. Together they make this a two-part project: the plugin on the printer, which can fire some
cameras by itself, and the box, for the cameras it cannot reach.

## 2. What is already decided

| Topic | Decision | Where it came from |
| --- | --- | --- |
| Link between printer and box | USB serial, through a hub if needed | Measured: the Core shows up on the U1 with a stable by-id name |
| The printer's 4-pin port | Not used | It is CAN, down and unconfigured **(measured)**; the shield speaks RS-485 **(measured: CA-IF4820HS)** |
| First box | The ESP32-S3 dev board on hand, MicroPython, Bluetooth as its first output | Your call on 2026-11-17, after it passed check 14 of section 8; it carries the work until the XIAO and the shutter cable arrive |
| Bambu's kit | Optional test box: unmodified hardware, stock firmware, our own script on it | Was the first box (your call on 2026-11-16) until 2026-11-17 |
| Second box | Seeed XIAO ESP32-C3 wired onto the same shield | Needed for phone Bluetooth |
| The box people will build | The XIAO on our own carrier board | Bambu's shield only speeds up testing; your call on 2026-11-16 |
| Box firmware language | MicroPython | Runs on the S3 and the ESP32-C3 boards alike; pins differ per board |
| Order of the work | The box's firmware first, then the plugin finding it, then a test shot from the page | Your call on 2026-11-17; each step is tried on the Mac before the printer |
| When a shot is taken | When the layer number changes, head wherever it is | Your answer 5; a parked head is a later nice-to-have |
| Scope | U1 first, written for any Klipper printer with Moonraker | Your answer 6 |
| Publishing | Your personal GitHub, channel `experiment`, AGPL-3.0 | Your answers; `testing` and the Bespok3d store from 0.2.0 (your call, 2026-12-06) |
| Bambu's code | Nothing copied, not even `boot.py` | Its licence allows use only through MakerWorld **(read)** |
| Reflashing the Core | Not possible, so not planned | A forum user's esptool run reports "ESP32-C3 in Secure Download Mode" with flash encryption on, and nobody in that thread got custom firmware to run **(read)** |

## 3. The three pieces

```text
  Moonraker (loopback)        USB serial, text lines          optocouplers, servo, Bluetooth
        |                            |                                   |
  [ plugin service ] ---------- [ the box ] ------------------------ [ camera ]
   on the printer        Core or XIAO on the shield
```

1. **The plugin**, on the printer: a supervised Python service. It watches the print, decides when
   a shot is due, and tells the box. It never sends G-code and never changes the printer.
2. **The box**: a microcontroller on the trigger shield. It knows how to fire a camera and
   nothing about printing.
3. **The line between them**: a small text protocol over USB serial. This is the only thing the
   two sides share, so either side can be replaced without touching the other.

## 4. The plugin, on the printer

### 4.1 What it places

Modeled on `print-scheduler`, which is the closest worked example: a service on the system
interpreter with no dependencies, one nginx location, state under `$BESPOK3D/var/`.

| Manifest part | Value (proposal) | Note |
| --- | --- | --- |
| `name` | `layer-intervalometer` | Decided 2026-11-16 |
| `category` | `camera` | Thermal Master uses it; `printing` is the other candidate |
| `channel` | `experiment` | `testing` from 0.2.0, the first store release |
| `printer_specific` | `false` | Nothing in it is a U1 fact |
| `requires.capabilities` | `klipper-generic` | As both examples |
| `permissions` | `web-location`, `managed-service`, `restart` | No Klipper or Moonraker config is placed in version 1 |
| `install.place` | one `web-location`: `files/etc/nginx/locations/layer-intervalometer.conf` | |
| `install.service` | `/usr/bin/python3 -u $BESPOK3D_PLUGINS/layer-intervalometer/files/bin/layer-intervalometer.py` with `--bind 127.0.0.1 --port 8096`, and later `--moonraker http://127.0.0.1:7125 --state-dir $BESPOK3D/var/lib/layer-intervalometer` | Standard library only, so no venv and no wheels. Version 0.0.1 passes only the first two; an argument is added in the change that first uses it. **`--moonraker` since 0.0.6**; no state directory yet (the shot record is in memory) |
| `install.data` | `layer-intervalometer` | As `print-scheduler` declares its own. Not declared in 0.0.1, which keeps no state |
| `install.restart` | `web` | Nothing restarts Klipper or Moonraker |
| `endpoints` | "Layer intervalometer", `/layer-intervalometer/` | |

**Since 0.10.0** also a `moonraker-component` and a `moonraker-config` (section 4.13), so the
permissions and `install.restart` name Moonraker too.

No patch, no Klipper extra, no install script. Uninstalling removes the
service and the location and leaves the printer exactly as it was.

The serial port is opened with the standard library (`os`, `termios`, `select`). That keeps the
plugin free of wheels, but it depends on the printer's Python having `termios`, which is check 1
in section 8.

### 4.2 The service, one job per module

| Module | Its one job |
| --- | --- |
| `cli` | Arguments, threads, shutdown |
| `moonraker` | Read `print_stats` over loopback HTTP; a refusal (401, 403) is its own outcome, not a silent failure. **Written in 0.0.6**: never raises; outcomes `refused`, `error` (any other status, or not JSON), `unreachable`, `klipper-not-ready` (no `print_stats` in the answer) |
| `print_status` | Moonraker's answer to the `print_stats` query in, one reading out (state, file, layer, total), or no reading when Klipper is not ready. Plain logic. **Written 2026-11-18, not yet used by the service** |
| `print_tracker` | Status in, events out: print started, layer reached (with the layers a poll missed), print ended. Plain logic, tested with lists of values. **Written 2026-11-18, not yet used by the service** |
| `shot_policy` | Decide whether an event becomes a shot under the settings. **Written 2026-11-18, used since 0.0.6:** every layer (layer 0 included), and a last shot for every ending but `ended-unseen`. **Since 0.0.7:** every N layers (a shot when a new block of N begins), the frame at print end as a setting, and the frames lost to unseen layers counted here. The switch is read by `print_follower`, the minimum gap kept by `shot_spacing` |
| `print_follower` | **Since 0.0.6.** A thread: read Moonraker, feed the tracker, fire for each due shot through the box watch, record the outcome. Once a second while following a print, every 5 s otherwise. A reading with no status changes nothing. **Since 0.0.7:** shots only while Take pictures is on (those due while off are counted), through `shot_spacing`; the record written after every event. How it words a shot and a reading is `follower_reports` |
| `shot_spacing` | **Since 0.0.7.** The minimum gap in front of the box, for every shot (layer, last frame, test shot): a shot due inside the gap waits for the rest of it, then fires (your call, 2026-11-25). Only a shot the box was sent counts as the last one |
| `box_finder` | Find the box among `/dev/serial/by-id/` names, by the rules in 4.3. **Split out of `box_watch` in 0.0.6**, which keeps the open box, rechecks it and fires it |
| `serial_line` | Open the port, read a line, write a line, with timeouts |
| `box_protocol` | Speak the protocol of section 5: hello, configure, fire, and what each reply means |
| `settings`, `settings_store` | **Since 0.0.7.** The settings of 4.6 that milestone 4 brings (Take pictures, every N layers, minimum gap, frame at print end), a posted change checked strictly (all or nothing), a file read back leniently; the store holds them under a lock and keeps them in `$BESPOK3D/var/lib/layer-intervalometer/settings.json` |
| `interval_clock`, `print_clock` | **Since 0.0.8.** The countdown both time modes run on (counts only while told to; a shorter interval applies at once), and when the print's clock starts and stops |
| `free_running_timer`, `timer_run` | **Since 0.0.8.** The timer on its own thread (ticks once a second), its auto-stop, its pause while a print is followed when so set, and its last run's record |
| `service_parts`, `route_sources`, `clocks` | **Since 0.0.8.** Building and starting the parts (out of `cli`), what the routes are handed as one, and the wall and monotonic clocks as one value a test can replace |
| `json_file` | **Since 0.0.7.** A small JSON object in a file: read leniently, written in one rename, never fatal |
| `shot_record`, `shot_record_file` | Per print: shots asked for, shots confirmed, shots missed and why. **Written in 0.0.6, in memory** (the last 10 prints). **Since 0.0.7 also in `$BESPOK3D/var/lib/layer-intervalometer/shots.json`**, written after every event and read back at start; a print still followed when the service stopped reads back as `service-restarted`. Confirmed: the box answered with at least one output `ok`. Missed: any other answer, with its reason, and every frame lost to unseen layers. Also counted: shots due while Take pictures was off |
| `server`, `request_handling`, `page` | Routes, how a request reaches one (split out of `server` in 0.0.7), and the one page (`page_script`, `page_box_texts`, `page_print_view`, `page_settings_view`) |

`print_tracker` has the same shape as the tracker in Thermal Master's `timelapse.py`, which
already follows prints on your U1 by layer. It is written again here rather than shared, because
the two are separate repos with no common runtime library. If a third plugin needs it, that is the
moment to ask where shared plugin code should live.

### 4.3 What the service refuses to do

The plugin sits beside four live toolhead links, so most of its rules are refusals.

- **It never opens a device by `ttyACM` number.** On your U1 `ttyACM0` to `ttyACM3` are the
  toolheads **(measured)**, and opening one takes Klipper down.
- **It only considers by-id names that start with `usb-Espressif_USB_JTAG_serial_debug_unit_`**
  (the Core) **or `usb-Espressif_Systems_Espressif_Device_`** (the S3 on MicroPython 1.29.0,
  **measured on a U1 on 2026-11-19**: 0.0.4 listed it as "not a box name", fixed in 0.0.5), or
  the one exact by-id name you pin on the settings page. A name containing `Klipper` is never a
  candidate, whatever else matches. Since 0.0.2 (your call on 2026-11-17) names starting with
  `usb-MicroPython` are candidates too; that was the guess for the S3 and turned out wrong for
  it, and no board has been seen under that name **(inferred, kept)**. The page lists every
  serial device by name, so a new board's real name is read off the page the first time it is
  plugged into the printer. A port pinned by hand
  (`--box-port`, for a Mac, which has no `/dev/serial/by-id`) is tried first, unless its name
  says Klipper or is a numbered `ttyACM` or `ttyUSB`.
- **It sends nothing but `hello` until the device has answered as a box.** A device that answers
  anything else is closed and left alone, and the page says so. Since 0.0.3 a found box is also
  sent `fire <n>`, only when the page's test shot is pressed, and one exchange at a time: the
  box watch's recheck and a test shot never share the port at once.
- **It never sends G-code and never writes to Moonraker.** It reads print status and nothing else.
  Since 0.10.0 it also tells its own Moonraker component that something changed (section 4.13).
  **One exception decided 2026-11-29, not built yet (section 4.10):** for parked shots it sets a
  variable on its own park macro with `SET_GCODE_VARIABLE`, and nothing else.
- **A shot it cannot confirm is recorded as missed, with the reason.** Nothing fails silently.
- **With no box plugged in it idles.** A print is never affected by this plugin being broken,
  absent or confused.

### 4.4 When a shot is taken

- The service asks Moonraker for `print_stats` (state, filename, `info.current_layer`,
  `info.total_layer`) once a second while a print is active, and less often when idle.
- A shot is due when `current_layer` changes during a print. That is the moment the slicer's layer
  change G-code runs, so the picture shows the part as it stood after the previous layer.
- The layer number exists only if the slicer sends `SET_PRINT_STATS_INFO`. Thermal Master relies
  on the same thing on the U1 and it works there **(read, from its docs)**. Where no layer number
  arrives, the page says so plainly instead of taking no pictures in silence.
- What `print_stats` does on the U1, as two sibling plugins measured it there **(read, from their
  notes: Thermal Master's `ROADMAP.md` Phase 9, 2026-09-28 and 29; print-scheduler's
  `notes/design-findings.md`)**, and what `print_tracker` does with it:
  - Layers are null on standby. Klipper sets the layer to 0 when `SET_PRINT_STATS_INFO
    TOTAL_LAYER` arrives, the first line of the start G-code, so layer 0 is the bed before it
    has heated; on a 150 layer cube the layer read 0, then 25 six minutes in, with Snapmaker
    Orca. The tracker reports layer 0 like any other, and **layer 0 gets a shot (your call,
    2026-11-18): the empty bed before the print starts, without which a timelapse looks
    wrong.**
  - `printing` covers the minutes of homing, cleaning and meshing before the first line.
  - `complete` and `cancelled` are latches: held until the print is dismissed on the screen,
    then `standby`. A tracker that starts on a held state reports nothing, and a held state
    ends a print once, however long it is held.
  - Active then `standby` is a print cut off by a Klipper restart: ended as `interrupted`.
  - A layer that lasts less than a poll is never read. The tracker counts such layers in
    `layers_unseen` for the shot record.
  - A file that changes, or a layer that goes down, while a print is active is taken as a new
    print whose start fell between two polls **(inferred: Moonraker's job queue can start the
    next file at once; not seen)**.
- Polling once a second means a shot can be up to a second late, and the head is wherever it is.
  You accepted that for version 1.
- **One extra frame when the print is over, however it ended (your calls, 2026-11-18):**
  complete, cancelled or failed, because a timelapse of a print that went wrong is how you find
  out why. After a completed print it is also the only frame where the head is reliably out of
  the picture. `interrupted` (a Klipper restart) counts as failed (inferred from your answer).
  `ended-unseen` gets none: the next print is already running by then. Written as
  `shot_policy.py` on 2026-11-18. **Since 0.0.7 the setting "Frame at print end", on by default.**
- **Minimum gap (0.0.7, your call on 2026-11-25): a shot due inside it waits for the rest of the
  gap, then fires**, for every shot including the test shot. Default 2 s, 0 to 60. While it waits
  the follower reads no layer, so a gap longer than a layer loses frames, recorded as
  `layer-unseen`.
- Option still a proposal: a settle delay between the layer change and the shot.
- Paused prints take no shots, because the layer does not move.
- **Wired in 0.0.6 (your call on 2026-11-19): every print is followed and shot while a box is
  found.** There was no switch until the settings of milestone 4. **Since 0.0.7 Take pictures is
  a switch, off by default (your call, 2026-11-25)**; every print is still followed, and shots
  due while it is off are counted, not asked. With no box the due shots are still recorded, as missed with `no-box`,
  so the page says why there are no pictures. **On a U1 on 2026-11-21 (reported by Mauricio, no
  log or photo of the page):** the service found the S3, saw the print start and sent a shot per
  layer, and the phone took many pictures. The end of the print was not watched (over 250
  layers), so the frame at print end and the counts are still unseen.

**Shot modes (added 2026-11-21, from a maker's ideas at the booth, taken up by Mauricio).**
Three ways a shot becomes due. Whichever mode asks, the box only hears `fire <n>`: it stays a
box that answers fire events and knows nothing of layers or clocks (your call). The timing lives
in the service, so there is one shot numbering and one record.

1. **Per layer, every N layers.** N is a setting; N = 1 is what 0.0.6 does and the default
   (proposal). Layer 0 and the frame at print end are shot whatever N is (proposal, from the
   calls of 2026-11-18). A shot is due when the layer crosses into a new block of N
   (`layer // N` goes up), not only when it lands on a multiple, so a layer the poll never saw
   does not lose its frame (proposal). **Built in 0.0.7.**
2. **Time, during a print.** Every T seconds while a print runs: a traditional timelapse, head
   wherever it is. The clock starts at layer 1, after the layer 0 frame, because on the U1
   `printing` also covers homing, heating and meshing; it stops while the print is paused and
   when the print ends (proposal). **Built in 0.0.8** (your calls, 2026-11-25): 10 s by default,
   1 to 3600; a print that never reports a layer starts the clock with the print; layer 0 and the
   frame at print end are still shot; layers no poll saw cost nothing in this mode
   (`interval_clock.py`, `print_clock.py`, `print_follower.time_round`). **Changed in 0.0.9**
   (your call, 2026-11-27, after the Ender run of section 4.9): the opening frame is taken when
   a print seen from its start starts (no layer yet, or layer 0), and layer 0 takes none, so a
   printer that reports no layers gets the empty bed too and the U1 still gets it once; a print
   picked up in its middle gets no opening frame (`shot_policy.start_decision`).
3. **Free-running time, detached from any print.** Every T seconds whether or not anything is
   printing, started and stopped from the page: for a timelapse of prints being assembled, or a
   whole session at the bench (your call). Proposal: start and stop are POST routes behind the
   same auth as `/test-shot`; an optional stop after a number of hours, so a forgotten timer does
   not run all night; the page says plainly that a timer is running and how many shots it took;
   a restart of the service or the printer ends the timer, and nothing resumes it on its own (a
   camera that starts firing by itself after a power cut would be a surprise). **Built in 0.0.8**
   (your calls, 2026-11-25): 10 s by default; stops by itself after 8 h unless set otherwise (0
   for never, up to 72 h); the first picture at the start; independent of Take pictures; routes
   `/timer/start` and `/timer/stop`, guarded; the last run's record in memory
   (`free_running_timer.py`, `timer_run.py`). It notices a print through the follower, so up to
   one idle poll (5 s) after the print starts.

**A print that starts while the free-running timer runs** is a setting, not one fixed rule (your
call): both fire into one sequence; the print takes over until it ends and the timer then goes
on; or the timer fires only while nothing is printing. **The default is both fire** (your call,
2026-11-21): nothing the user switched on stops by itself, and the minimum gap keeps a layer shot
and a timer shot from landing a second apart.

**Shutter wear** matters for a camera with a mechanical shutter, a DSLR on the cable or on
infrared; for a phone or a mirrorless camera it is not an issue (your word; a mirrorless body
set to its mechanical shutter would still wear it, recalled, not looked up). The plugin cannot
tell what is on the far end, so the page shows an estimated shot count beside an interval, as
information and with no warning (proposal). For scale: a shot every 10 s for 8 hours is about
2,900 frames, against the D7000's tested 150,000 cycles.

### 4.5 The page and its endpoints

One page at `/layer-intervalometer/`, relative URLs only, in the scheduler's arrangement: the page itself
unguarded so it can explain a missing login, everything that reads or changes state behind
Moonraker's `/access/user`, and `/health` unguarded for diagnosis.

**Since plugin 0.0.10 (written 2026-11-29, not yet on a printer) the page is mockup D:** one page
reflowed, never two copies. On a wide screen, cards on a twelve-column grid (now printing with a
layer bar and the followed print's counts, the box and what each output needs, the plan, the
setup checks, the recent prints, the free timer, help and diagnostics); on a phone one column,
the test shot a large round button, then setup, plan and the print, with timer, prints, box and
help folded. Take pictures is a header switch that posts itself alone at once (his call); the
plan and the timer save apart, each filling back only its own fields. The setup card ticks only
what the page has seen. No per-shot strip yet (his call: counts and a layer bar; the strip comes
with the timeline screen). Bespok3d's palette, light and dark, nothing fetched from elsewhere.
Checked in a browser against a pretend service at 1280 and 390 px, light and dark, no script
errors, no sideways scroll on the phone.
**On his U1 (2026-11-29, his screenshots):** both layouts on a Mac and an Android phone, the
test shot ticking setup, the switch kept across a reload, the layer bar and counts moving. The
card emptied as the printer said complete, before the end picture was counted: **0.0.11** keeps
the newest print's counts under "Last print" until the next print. An unsaved timer change
was lost on a reload, as expected: nothing is kept until its Save is pressed.
**0.0.13 (written 2026-11-29 evening, while he rested; passed on his U1 the same night with box 0.4.0, his word and screenshots: the line read "waiting for its paired phone, listed as" the box's name, "a phone is connecting" and "a paired phone is connected"):** the box card's
Bluetooth line from the box's `status` (ready to pair and the listed name, waiting for its paired
phone, connecting, a paired phone connected), "Forget paired phones" (two presses within five
seconds, POST `/box/forget-phones`, 409 for no box or an older firmware), and "Go through setup
again" scrolling up to the Next step card (his ask).
**0.0.27 (written 2026-12-05, with box firmware 0.6.1; not yet on a printer):** the box card's
faults line (`box-faults`: none since the box started, or how many and the last one), and a
**"Box faults"** card, folded on every screen as the guides are, between the timer and the
guides: the last 20 faults the printer saw, newest first, each with when, which box and
firmware, the count, name, place and time on the box, and its traceback folded under it, set
as text. "Ask the box now" posts `/box/faults/ask` (409 with no box); the card reads
`/box/faults` (GET) at start, after the button, and when the box card's count changes. Both
paths have their own guarded nginx locations. Checked in Chrome against the real service and a
pretend box 0.6.1 on a pty: no script errors.
**0.0.12 (his asks and calls, the same afternoon):** "Not saved yet" beside each card's Save
while its fields differ from what is in force, and a question before leaving the page then;
folded cards laid out as blocks, since Safari ignored their flex gap and the buttons touched. A
status card ("Ready to shoot") was written and dropped the same hour: it repeated the header and
the box card. In its place a **"Next step" card**: only the first open step (box, a test shot
sent through any output, "Did your camera take it?" Yes or No), then **"Needs attention"** (the
newest print's misses until acknowledged, a print by layer with no layer number after ten
minutes), and nothing when all is well, the plan card taking the row. It never assumes the
camera or how many: any output that sent is enough, as in the shot record. The Yes and the
acknowledgement are kept with the settings (`camera_confirmed_on_port`, the box's port, so a
different box asks again; `misses_acknowledged_for`, the print's start). The camera tips became
**Guides**, a folded card at the bottom with seven sections, linked from the box card's outputs,
the No answer and the missed shots; "Go through setup again" clears the Yes. His calls: no
"what do you fire" setting for now (the question alone), Take pictures off is not a step (the
header says it), the timelapse preview card later, a live preview card later as a full-width row
between the print and box row and the plan row.
**0.6.0 (written 2026-12-11, his calls that morning; not yet on a printer):** a tidy-up of the
page. The small picture from a camera on USB is a row of the print card, under its counts, and
the "Latest picture" card is gone; "Show the whole picture" opens a **Whole picture** card across
the page, under the print and box row (the place kept for a live preview), with a Close button.
The box card is a **row per device**: the box, the camera on USB while the companion is
installed, and the phone while the box has a radio. Each row has the device's name on a label
whose dot gives its state, then the state in words, at most a hint, and its faults. The board,
firmware and port are folded under "Details". Two references shaped it: Carbon's status
indicators (the label's words matter most, and colour is never alone) and SaaSFrame's note that
"connected" and "last failed" are two facts, not one green dot, so the faults keep a line of
their own. The **"Box faults" card became "Faults"**, one list for the box and the companion
(companion 0.4.0), each fault marked with where it came from, and "Ask now" asks both; with no
companion installed it says what it takes and links to the Camera on USB guide. The guides lost
their "measured on" asides, which `TESTED_HARDWARE.md` holds, and their mid-sentence
parentheses; the help card's paragraph became a list of points. Checked in Chrome against the
real page with a stand-in status, wide and at 390 px: no script errors.
**0.6.2 (written 2026-12-12, his calls that evening):** drawings in the guides. Of the three ways
offered (no pictures on the page, small inline SVG drawings, or photos shipped with a route of
their own) he chose the drawings: they load nothing, follow the light and dark themes through the
page's palette (the `gd-` classes), and show hardware and the printer, which do not go out of date
when the page changes. Screenshots of the page stay out of the page, and few and cropped in
GUIDE.md. Seven sections carry one, between what you need and how to set it up: the shutter cable
(tip shutter, ring focus, sleeve common), infrared (remote release mode, about 4 m), the servo
(a single-arm horn, round at the screw and tapering to its tip, his ask; resting just off the
button and pressing it with its turn of about 45 degrees), the phone (pressing volume up), the
camera on USB (the hub drawn dashed and marked optional, his correction: a camera alone plugs
straight in), parked pictures (a U1's bed to scale from above, the docks at the back, the spot the
service picks) and layer numbers (every layer, every 3 layers, a video length; layer 0 and the end
picture in each). Each has a title read out by screen readers and at most a caption. Drafted in
chat and reviewed by him first; checked in Chrome, light and dark, wide and at 390 px.

| Path | Method | What it does | Guarded |
| --- | --- | --- | --- |
| `/` | GET | The page | No |
| `/health` | GET | Service alive, version | No |
| `/status` | GET | Box found or not, its version and outputs, current print, shots this print. Since 0.0.2: the box and every serial device by by-id name and kind. Since 0.0.6 also `moonraker` (`ok` or why not) with its `detail`, `print` (state, file, current and total layer, or null) and `prints` (the shot record, newest first). Since 0.0.7 each print also carries `pictures_off`, and `record_problem` says why the record could not be saved, if so | Yes |
| `/summary` | GET | **Since 0.10.0.** What a card in another interface shows (section 4.13) | Yes |
| `/settings` | GET, POST | Read and change settings. **Since 0.0.7.** GET answers `settings`, `kept_in_a_file` and `problem`; POST takes `application/json` with any subset of `take_pictures`, `every_n_layers`, `minimum_gap_s`, `frame_at_print_end`, checks all of it before changing anything (400 with the reason for an unknown name or a value out of range), and answers like GET | Yes |
| `/test-shot` | POST | Fire once, now. Since 0.0.20 with the outputs chosen on the box card, to a box on firmware 0.5.0 or later; with every output switched off nothing is sent and the answer is `nothing-chosen` (409). Since 0.0.3: takes `application/json` only (any JSON object, the page sends `{}`), checked once for every POST in the dispatcher; sends `fire <n>` to the found box, numbering shots from 1 per service run, and answers with the outcome: `fired` and each output's result (200), `no-box` (409), `no-answer` (504, and the box is dropped so the next shot starts with `hello`) | Yes |
| `/timer/start`, `/timer/stop` | POST | **Since 0.0.8.** Start the free-running timer (unless it runs) and stop it; JSON only, like every POST; both answer `running` and the last `run` (started_at, stops_at, ended, asked, confirmed, missed), which `/status` also carries as `timer` | Yes |
| `/shots` | GET | The record for recent prints. **Not built:** `/status` carries the record (`prints`), so this route has not earned its place | Yes |

### 4.6 Settings (a proposal; those marked built are in 0.0.7 and 0.0.8)

| Setting | Default | Meaning |
| --- | --- | --- |
| Take pictures | off | Off until switched on, like Thermal Master's timelapse. **Built in 0.0.7; off confirmed (your call, 2026-11-25)** |
| Outputs | cable | Any of cable, servo, Bluetooth, infrared, limited to what the box reports |
| Infrared remote | Nikon | Which maker's burst the infrared output sends; only shown when the box has that output |
| Focus lead | 200 ms | Focus line closed this long before the shutter line |
| Shutter hold | 150 ms | How long the shutter line stays closed |
| Settle delay | 0 ms | Wait after the layer change before firing |
| Minimum gap | 2 s | Never fire twice within this; a shot due sooner waits, then fires. **Built in 0.0.7, 0 to 60 s** |
| Frame at print end | on | One last picture once the print has ended. **Built in 0.0.7** |
| Shot mode during a print | per layer | Per layer, or time (section 4.4, shot modes; added 2026-11-21). **Built in 0.0.8** |
| Every N layers | 1 | Per layer mode: a shot every N layers; layer 0 is always shot, the frame at print end when its setting is on. **Built in 0.0.7, 1 to 1000** |
| Interval during a print | 10 s | Time mode: seconds between shots, counted from layer 1. **Built in 0.0.8, 1 to 3600 s; default your call, 2026-11-25** |
| Free-running timer | stopped | Started and stopped from the page, not a stored on or off. **Built in 0.0.8** |
| Free-running interval | 10 s | Seconds between the timer's shots. **Built in 0.0.8, 1 to 3600 s** |
| Stop the timer after | 8 h | In hours, 0 for never, up to 72. **Built in 0.0.8; 8 h your call, 2026-11-25** |
| A print while the timer runs | both fire | Both fire, or the timer pauses while a print is followed. **Built in 0.0.8 with two choices** (your call, 2026-11-25: "the print takes over" and "the timer only while nothing prints" came to the same thing) |
| Servo rest and press angle, press time | to be measured | Only shown when the box has a servo output |
| Box | automatic | Or one exact by-id name |
| Moonraker API key | empty | Only needed where logins are forced |

What the camera research of 2026-11-17 puts against this table (`hardware/nikon-d7000.md`):

- **Outputs.** On the D7000, infrared cannot be combined with the cable or the servo. Infrared
  needs the camera's release-mode dial on its remote position, and in that position neither a
  full press of the camera's own shutter button nor the cable releases; both only focus
  **(measured: check 8, 2026-11-27)**. A servo on that button can do no more than the button
  (inferred). So the page says so beside the choice instead of letting both be chosen in
  silence.
- **Focus lead.** 200 ms is a guess, and the D7000 needs none on manual focus: both lines
  closed at the same moment released a sleeping camera **(measured: check 11, 2026-11-27)**. On
  autofocus the camera holds the release itself until focus is found or fails (measured, the
  same run). 200 ms stays the default, as a margin for bodies not yet tried and for waking a
  sleeping one (his call, 2026-11-28; section 10, open 10 answered). Built in box firmware 0.2.0.
- **Minimum gap.** The body shoots up to 6 frames a second **(read: Nikon's announcement)**, so
  on this camera 2 s is far more than the camera needs.
- **A line the page needs, whatever the output:** manual focus is recommended; autofocus works
  with caveats (section 10, open 12 answered on 2026-11-28). With
  autofocus on, it refuses a release it cannot focus for **(read: pages 82, 296 and 300)**, and
  no output of ours can see that, so the box would report a shot the camera never took. On his
  camera, as it is set, a cable shot on autofocus released after a failed focus **(measured:
  check 11)**, so there the cost is a frame out of focus and a late release rather than a lost
  one; which setting decides it (likely Custom Setting a2) was not read. Manual focus stays the
  advice either way.

### 4.7 The web request output (second story, later)

One more kind of output beside the box, living entirely in the service on the printer. It never
runs on the box: the service is already on the network and already knows when a layer changed,
and the box's one radio is better left to Bluetooth.

- **What it does:** on every shot, one HTTP request to an address set on the settings page,
  carrying the shot number, the layer, the total layers and the print's file name.
- **What it does not do:** pull a frame out of a video stream, store pictures, or know any camera
  by name. A Tapo camera, for one, offers RTSP and ONVIF **(read: Tapo's own FAQ)**, so something
  between the printer and the camera has to take the frame. That is the receiver's job.
- **Rules it keeps:** only `http` and `https` addresses; a short, bounded wait for the answer; a
  failure is a missed shot with its reason in the record, never a silent one; it never delays or
  blocks the box's shot; an address can carry a secret, so once saved it is never shown back on
  the page, only whether one is set (the way Thermal Master treats the Moonraker key).
- **What it shares with the box:** the shot policy (enabled, settle delay, minimum gap, frame at
  print end), the shot number and the shot record. One layer is one shot, whichever outputs
  fire.
- **What already exists, so nobody is surprised:** Moonraker's timelapse component takes a
  snapshot per layer from a webcam that has a snapshot address, and Home Assistant can trigger on
  the printer's layer number by itself. What this output adds is one place for the rules and the
  record.

### 4.8 The camera on USB output (third story; companion package `layer-intervalometer-usb`, decided 2026-12-01)

The camera hangs on the printer's hub by its own USB cable and is released with the standard
"take a picture" command of the picture transfer protocol (PTP) that most cameras speak on that
cable. No box.

On a U1, the ELPH 170 IS with Canon firmware 1.00A and CHDK returned unsupported operation for the ordinary
trigger. A fresh session with libgphoto2 2.5.34's CHDK driver saved one JPEG using image
capture and returned its path. The companion opts into that driver using its own gPhoto
profile. Only that driver uses synchronous capture. The camera worker keeps ownership of a
slow capture after the reply deadline and logs the returned file without polling for events.

**From his logs (read 2026-12-09; written as usb 0.2.1 and plugin 0.3.4, not yet on a printer):**
his request-to-file times were 4.5 to 6 s through CHDK, against 1.5 s in the companion and 5 s in
the plugin, so every saved picture was counted `slow`, then missed. The companion now waits 8 s and
the plugin 9 s for it (a box still 5 s). Every `double free or corruption (out)`, exit code -6, came
on the first shot after the camera had left USB and come back: its battery flat (the Benchy), or
switched off and on (twice); `dmesg` gave the same camera a new device number each time (5 to 19),
and gphoto2's port carries it (`usb:<bus>,<device>`). The worker kept the handle opened on the old
port, and the CHDK driver crashed on it. Now, before each shot, the worker compares the camera's
port with gphoto2's detection (which lists USB devices and never talks to the camera) and, when it
has changed or gone, opens the camera again and keeps the old handle untouched, never closed: a
call through it is what crashed. Also read: the ELPH answers `gphoto2-6` when started without
CHDK (05:18 in his log: the "kept on the card" line of the ordinary driver, then two `gphoto2-6`).
*To measure:* a test shot, the camera switched off and on, another test shot: no crash, both
saved and both `ok`; a print with the park wait at 6 s: every picture counted as sent.

Measured on the Mac on 2026-11-29 (check 9): three bodies, Canon EOS 1000D, Nikon D3100 and
Nikon D7000, release over USB through gphoto2 with the picture kept on the card, and the D7000
reports the new file and the shots left on the card as events. So this output can say "taken",
not only "sent", and can show battery and card space; the shape is fire with
`--trigger-capture` semantics, then listen for `FILEADDED` and `CAPTURECOMPLETE` with a timeout,
never block inside a capture call (the D7000's `--capture-image` took over 30 s). The Python
binding (`gphoto2` 2.6.4 on PyPI) ships manylinux_2_28 aarch64 wheels for cp311 with the library
inside (checked 2026-11-29), which settled the choice of gphoto2 below. The U1
is aarch64 with glibc 2.38 (Buildroot) and Python 3.11.8 (measured 2026-11-29), so that wheel
fits. On the Ender (Linux arm64, gphoto2 from Debian) the D7000 was seen and released the same
way and reported `FILEADDED` (measured 2026-11-29). Caution for the printer: the U1's rear USB
port sits behind its internal hub, which also carries the main MCU (file 17 of the handoffs), so
the hub test has to watch Klipper's link as well as the camera. Nothing has run on the U1 yet. What
was read about the D7000 on 2026-11-17 is in `hardware/nikon-d7000.md`, under "USB".

**Decided (his calls, 2026-12-01):**

- **gphoto2 speaks to the camera**, through its Python binding (`gphoto2` on PyPI, the wheel
  carries libgphoto2 inside), not a PTP implementation of our own. It already knows the bodies
  measured here and a very long list more.
- **It lives in a companion package, `layer-intervalometer-usb`, in `usb-camera/`**, beside
  `park-macro/`, not in the plugin. The plugin stays standard library Python on the system
  interpreter (its `CLAUDE.md`); the companion has a venv of its own with the pinned wheel, the
  way Thermal Master ships numpy and pyusb. A collection with every Layer Intervalometer package,
  and the companion in the standalone tarball, are for later.

**Proposed shape (written as plugin 0.0.19 and companion 0.0.1, 2026-12-01; nothing measured on
a printer yet; the companion was run in the cloud workspace with the real gphoto2 wheel and no
camera, and the plugin's box watch found it and was answered `fired <n> usb=no-camera`):**

- **The companion looks like one more box.** It is a supervised service that listens on a Unix
  socket, `/tmp/layer-intervalometer-usb.sock`, and answers the line protocol of section 5 the
  way a box does: `hello` gives `box layer-intervalometer <companion version> board=usb-camera
  outputs=usb`, and `fire <n>` gives `fired <n> usb=<ok or reason>`. So the shot policy, the
  numbering, the shot record, the test shot and the page's box card all work unchanged, and a
  companion that does not answer is a missed shot with its reason, as with a box. `status` and
  `forget` are answered `unknown`, as an older box answers them, so the page shows no radio.
  Since companion 0.3.0 it also answers `camera` (section 5): whether a camera is open and which,
  checked every 5 s between shots, so the box card can name the camera, or say none is found,
  without a shot (plugin 0.5.0; his call, 2026-12-10). And `picture`: the latest shot's whole
  JPEG for the page, beside the thumbnail it keeps of every new picture (section 5). Since
  companion 0.4.0 it answers `faults` and `fault-trace` too, as box firmware 0.6.1 does, with the
  faults it got past (section 5): its camera process ending on its own, and any error it caught
  and went on after. A shot the camera refused is not a fault but that shot's miss. An error
  between shots used to end the thread that owns the camera, and every shot after went
  unanswered until a restart; since 0.4.0 it is counted and the next round goes on.
- **The plugin tries the socket after the serial candidates** (`box_finder.py`): a box plugged in
  wins. Only one box at a time is fired, as before; firing a box and a USB camera together is
  for later. Until plugin 0.2.1 that held only for a box already there when the search ran: a
  found companion was kept, and a box plugged in later was never greeted. Since 0.2.1, while the
  companion is held, the serial candidates are greeted whenever their list changes and at each
  30 s recheck, and a box that answers takes the companion's place (`box_watch.py`; written
  2026-12-08, tested against a pretend box on a pty and a pretend companion on a socket, not yet
  on a printer). Greeting a port that does not answer holds the line for up to about 6 s, which
  is why it is not done at every 5 s look.
- **Since plugin 0.4.0 the box and the companion are held side by side and fired together** (his
  calls, 2026-12-09; written, tested against a pretend box on a pty and a pretend companion on a
  socket, not yet on a printer): each on its own line and lock; the companion looked for apart
  (`look_after_companion`), its socket rechecked every 30 s; a box no longer takes its place. Each
  shot goes to both at once on two threads with one number, so the box's answer never waits on
  the companion's 9 s; the answers merge into one report (`merged_shot_report`), and a device that
  did not answer gives each of its outputs that outcome. `usb` is an output kind in `outputs_off`,
  on unless switched off. With no box found, the box's search holds only the box's lock, so a
  port that does not answer no longer holds up the camera's shot (the reason 0.2.1 greeted it only
  now and then). The shot record counts each output (`by_output`) and the shots one output missed
  while another fired (`partly_missed`); a shot is still sent when any output fired. The socket path is a constant on both sides, not an argument, so B3 and the
  standalone install agree without a setting; `/tmp` because it is the one place both the U1's
  root and the Ender's user can write, and the socket is gone after a reboot anyway.
- **What `usb=ok` means:** the camera accepted the trigger (`trigger_capture`), never that the
  picture is on the card. The new file arrives later as a `FILEADDED` event; the companion logs it
  per shot, so the log says which shot became which file. Showing it on the page, with the battery
  and the card space, is for a later version.
- **Bounded:** the companion answers `fire` within 1.5 s (the plugin waits 2 s). A trigger still
  running then answers `usb=slow`, and the trigger is left to finish. One thread owns the camera
  (gphoto2 is not used from two threads at once); requests wait for it with a deadline.
- **Reasons** in a `fired` line: `no-camera` (none found, even when looked for at once), `slow`,
  `busy` (a shot still running), `no-card` (since companion 0.4.1: the camera was triggered, but
  its last picture landed in its own memory, so this one will too and be lost; the first shot
  after the card goes missing still answers `ok`, since the file is seen only after the answer),
  `error-gphoto2-<number>` (gphoto2's own error number, so
  `error-gphoto2-7` for its I/O error). After an error the camera is closed and looked for again
  every 5 s. The page words the first three since plugin 0.0.19.
- **Which device it opens:** only a camera gphoto2's own detection lists on a `usb:` port, opened
  on exactly that port; it never names a serial port, so a toolhead or the main MCU is never
  opened. gphoto2's port list does include serial ports (`serial:/dev/ttyS0` in the cloud
  workspace, measured), which is why the port is named rather than left to gphoto2. With several
  cameras, the first listed. A setting for the camera is for later.
- **On opening, `capturetarget` is set to the memory card** where the camera has that setting
  (the Canons), so pictures are kept on the card as on the Mac (check 9). The camera's own
  settings are never changed otherwise.

**Companion 0.0.1 on the Mac against the Canon EOS 1000D (measured, 2026-12-01, reported by
Mauricio):**

- **With the PyPI wheel (Python 3.11 venv, libgphoto2 2.5.34 inside): passed.** Started with no
  camera: `hello` answered, `fire 1` gave `usb=no-camera`. Camera plugged in and switched on:
  `camera opened: Canon EOS 1000D` within the 5 s look. About 3 minutes idle, no fault. Then 7
  shots by hand over the socket (`nc -U`), each answered `usb=ok`, each fired the camera, and each
  logged its file about 1.4 s after the trigger (`_MG_4737.CR2` to `_MG_4743.CR2`, RAW, on the
  card). A repeated shot number (his slip) fired again, as it should: the companion keeps no
  numbers of its own.
- **With a binding built from source (Homebrew's Python 3.15, no wheel for it, so pip built
  against Homebrew's own libgphoto2, also 2.5.34): the process died** about a minute after start,
  idle, with a segmentation fault inside libgphoto2's Canon driver: `wait_for_event` received a
  property-change event and `_get_Canon_EOS_ImageFormat` read a bad pointer while naming the new
  value. Not seen with the wheel; why the two builds differ is not known. Lesson kept: a crash in
  the native library takes the whole companion down, and Python cannot catch it.
- **Companion 0.0.2 (written 2026-12-02, his yes):** the camera worker runs in a child process
  (`camera_process.py`, started with `spawn`, never `fork`); the companion keeps the socket and
  passes each shot over a pipe with a request number of its own. A child that dies makes that
  shot `usb=error-camera-crashed`, its exit code is logged, and a new child is started (by the
  next shot or the watch, once a second), no sooner than 5 s after the last start; a shot in that
  gap is `usb=error-camera-restarting`. Events are read only for 5 s after a shot (the 1000D's
  file came about 1.4 s after the trigger), never while idle. Run in the cloud workspace with the
  real wheel and no camera: a SIGSEGV sent to the child was logged as exit code -11 and a new
  child was up 5 s after the first start, the companion answering throughout.
  **0.0.2 on the Mac with the 1000D (measured, 2026-12-02, 00:04 to 00:09):** camera opened
  about 20 s after start (plug-in), 3.5 min idle with no fault, then 5 shots 5 s apart, all
  `usb=ok`, each CR2 (`_MG_4744` to `_MG_4748`) logged about 1.4 to 1.8 s after its trigger.
  **0.0.2 on the Mac with the D7000 (measured, 2026-12-02, 00:13 to 00:27):** opened about 20 s
  after start. With the lens on **AF** in a dark room, shot 1 (after 3 min idle) answered `ok` but
  its file came only 61 s later, and the camera thread was held all that time: shot 2 answered
  `slow` and fired once the thread was free, shots 3 to 5 `busy` (missed). The 61 s is probably
  libgphoto2's capture timeout (not checked in its source). With the lens on **M**, after 9 min
  idle, shots 6 to 10 all `ok`, each JPG logged 0.1 to 0.9 s after its trigger. So the cause was
  autofocus hunting, not idling: the guide must say manual focus for a camera on USB, and the
  page's wording of `slow` should name focus as the likely reason (a plugin change, later).

**Still to find out (in this order):** the D7000 on the Mac;
Lucio's EOS 40D on his computer with the gphoto2 tool (asked 2026-12-01), then with the companion;
the builder baking the `manylinux_2_28` wheel (it does not: see below); what the camera does
when it falls asleep; how long a battery lasts held awake on USB.

- **A warning from Nikon that bears on the whole story:** the manual says to connect the camera
  directly to the computer and not through a USB hub **(read: page 180)**. This story plugs the
  camera into the printer's hub, so the hub is the first thing to test on the printer.

**On a U1, 2026-12-02 evening (measured, his output; plugin 0.0.20, companion 0.0.2 run
by hand from `/tmp` on the U1):**
- **b3-builder cannot bake the companion yet:** it asks pip for `manylinux2014_aarch64` (glibc
  2.17), and every gphoto2 aarch64 wheel for CPython 3.11 on PyPI (2.6.1 to 2.6.4) is
  `manylinux_2_28` only. Adding `manylinux_2_28_aarch64` to the builder's platforms is the fix
  (his and Lucio's call; it would not suit a printer older than glibc 2.28). Until then the
  wheel was fetched with pip on the Mac and installed by hand into a venv in the U1's `/tmp`.
- **The 1000D on the U1's powered hub works:** found and opened, Klipper's log
  (`/oem/klippylogs/klippy.log`) with no MCU timeout or lost link while it was opened or while it
  fired during a print. Nikon's warning about hubs did not bite on this Canon.
- **A locked card reads as `gphoto2-3` ("Out of memory"):** with the card's write lock on, the
  release failed whenever the capture target was the card and worked into the camera's own RAM.
  Unlocked, the page's test shots were sent and the files landed on the card. Companion 0.0.3
  should word that error as a card that may be locked, full or missing (his OK).
- **A fake print parked per layer on the U1 with the USB camera:** 10 layers of a square 5 mm
  above the bed, no heat or extrusion (`b3_shared/timelapse/fake-print/
  LI_fake_cube_U1_10_layers.gcode`), park spot automatic: 11 asked, 11 sent, 0 missed, every
  picture parked and on the card (his report).

**No pictures on the page through CHDK (companion 0.4.2 and plugin 0.6.4, written 2026-12-14; not
yet on a printer).** A tester's ELPH 170 IS on CHDK (2026-12-13): the page's small picture stayed at
the print's first shot while 22 were taken, and "Show the whole picture" answered `gphoto2-108`.
His log: the first file read after the camera is opened works, every later one is file not found;
the shots all fire and land on the card. Read in libgphoto2 (master `29e59e2`): its CHDK capture
builds the new file's path and returns it but does not add the file to the filesystem cache, and a
clean folder is never listed again, so a later read cannot find it (the PTP driver adds files on
capture and on its FILE_ADDED events, which is why the 1000D and the Nikons work). No refresh is
reachable through python-gphoto2 short of `gp_camera_exit`, which is what crashed this driver
before. So a CHDK camera is asked for no thumbnail and no whole picture; `picture` answers
`chdk-no-pictures`, and `sends-pictures` (section 5) says so, for the page. The fix, adding the
captured file in `chdk_camera_capture`, is offered upstream under his name; once a python-gphoto2
wheel carries it, this can be lifted by version. *To measure:* Cameron's camera with 0.6.4 and
0.4.2: shots counted as before, no `gphoto2-108` in the log, the page's CHDK line.

### 4.9 The standalone install, without Bespok3d (decided and written 2026-11-27; not yet run on a printer)

**Why:** the Innovation Fund entry must install and run without Bespok3d, a hard requirement
Mauricio set for it. The `.b3` stays; this install sits beside it. It installs the
same service, page and nginx locations as the `.b3`.

**What the service needs from an install, and nothing more (read, from the code on 2026-11-27):**
the files under `plugin/files`, with `manifest.json` one level above `files/`, because the service
reads its version from there and says "unknown" without it. It also needs `/usr/bin/python3` with
`termios`, a started process with the arguments of the manifest's `install.service` and a data
directory for `--settings-file` and `--shot-record-file`. Last, the nginx location file, included
in a `server` block that defines the `apiserver` upstream. The service names nothing of Bespok3d
but its logger, so no change to it is planned.

**What Bespok3d does for it on a U1 that the standalone install has to do itself (read: the
daemon, `core/packages/services.py`, and the U1 adapter, `client/enroll-steps/` and
`jinni/service.sh`):**

- The files go under `/userdata`, which survives a reboot and a firmware update.
- A SysV init script starts the service with `start-stop-daemon -b -m`, logging to a file. No
  restart when it dies; the same holds here.
- The location file goes into a directory the `fluidd` nginx site includes: one line added to
  `/etc/nginx/sites-enabled/fluidd` at enrollment, then `nginx -s reload`.
- Boot: enrollment hooks `S99bespok3d` into the stock `S90lmd` with one `exec` line.
- **The write layer.** `/etc` sits on an overlay whose upper layer the boot wipes unless
  `/oem/.debug` exists. Enrollment first puts the screen's saved Wi-Fi in use and keeps the Wi-Fi
  config in `/userdata` with `/etc/wpa_supplicant.conf` linked to it, because a kept layer that
  starts with a stale Wi-Fi config can lose the printer from the network. Then it sets the flag and
  reboots. A firmware update wipes the layer and the flag; `/userdata` survives.

**The shape (decided 2026-11-27, details proposal):**

- **Where it lives:** a `standalone/` folder in this repo, beside `plugin/` and outside the
  `.b3`, so the plugin still carries no script. A build step packs `plugin/manifest.json`,
  `plugin/files` and `standalone/` into `layer-intervalometer-<version>-standalone.tar.gz`, so
  the service's code exists once.
- **In Python**, standard library only: both targets have Python, and the gate's ruff, mypy and
  pytest cover it. pytest runs install, update, repair and uninstall against a fake root. The boot
  script and the systemd unit are small text templates, written for this repo (nothing copied from
  the adapter).
- **One or the other, never both.** The installer refuses while the Bespok3d plugin is installed
  (its plugin directory under `/userdata/bespok3d` exists): the same port, the same box, and two
  files defining the same nginx locations, which nginx refuses. The plugin's page could say the
  same the other way round (proposal).
- **Running it again** updates the code and keeps the settings and the shot record. On a U1 after
  a firmware update it is also the repair.
- **The uninstaller** stops the service and removes the boot script or unit, the include line and
  the code. It keeps the settings and the record unless asked to remove them as well. On a U1 it
  leaves the write layer on: other things may rely on it by then.

**What his U1 shows (measured, read-only commands, 2026-11-27; his own U1, which has Bespok3d
enrolled, so its write layer is on and Bespok3d's own lines are in place):**

- **Boot:** `/etc/init.d/rcS` runs every `/etc/init.d/S??*` in name order, forking those without
  a `.sh` ending with `start`. ~~So a new `S95layer-intervalometer` runs at boot without an edit
  to `S90lmd`.~~ **Wrong, measured on his second U1 (stock) on 2026-11-30:** `rcS`
  expands `/etc/init.d/S??*` once, before `S01aoverlayfs` (on that list) mounts the write layer,
  so a script that exists only in the write layer is never run at boot. A boot trace in our
  script showed only `rcK`'s `stop` at shutdown and no `start` after the reboot; the page
  answered 502. A stock script's edited copy does run (rcS runs it by path after the mount). On his U1 `S90lmd` line 2 is Bespok3d's `exec /etc/init.d/S99bespok3d "$@"`.
- **No stock way to start from `/userdata`:** no boot script runs anything from there; only
  `S01aoverlayfs` (it mounts it), `S48setup-lava-env` (it makes folders and links) and
  `S61moonraker` (its temporary folder) name it. crond reads its crontabs from `/etc/crontabs`
  (`S01crond`), which is on the overlay too. So every way to start at boot needs the write layer.
- **The write layer, read from `S01aoverlayfs` itself:** at every boot, when `/oem/.debug` does
  not exist, it runs `rm -rf /oem/overlay/*`; then it mounts `/` as an overlay of the read-only
  squashfs with the upper layer in `/oem/overlay/upper`. `/oem` (`mmcblk0p8`) and `/userdata`
  (`mmcblk0p9`) are writable ext4. `/oem/.debug` exists on his U1, dated the day Bespok3d was
  enrolled. The flag is only read at boot, so a file written to `/etc` after the flag is set
  survives the next boot (inferred from the script; not tried).
- **nginx:** one site, `sites-enabled/fluidd` (a link to `sites-available/fluidd`), one `server`
  block on port 80; Bespok3d's include is at its line 101. `nginx.conf` includes `conf.d/*.conf`
  at the `http` level, where a `location` cannot go, so our include line has to go into the
  `fluidd` site, under `/etc`. `conf.d/upstreams.conf` defines `apiserver` as 127.0.0.1:7125
  (stock file, dated with the firmware), so our location file works as it is, as on the Ender.
- **Getting files on:** the SSH server is dropbear, with `/usr/libexec/sftp-server` (not on the
  PATH) and `/usr/bin/scp`, so scp from a Mac should work in either protocol (inferred). On the
  printer: curl 8.6.0 with OpenSSL 3.2.1 and `https`, BusyBox wget, and a Python with `tarfile`,
  `gzip` and `ssl`. **The printer can download from GitHub over HTTPS** (measured 2026-11-29:
  281 entries in `/etc/ssl/certs`, `curl https://github.com` answers 200), so a one-line install
  typed on the printer is possible. More U1 facts: `b3_shared/claude-handoffs/u1-facts.md`.

**On a stock U1 (proposal, now resting on the readings above):**

- Code in `/userdata/layer-intervalometer/`, data and log under its `var/`.
- Boot: `/etc/init.d/S95layer-intervalometer` (stopped by `rcK` at shutdown) and, **since 0.0.18,
  one marked line right after the first line of the stock `/etc/init.d/S99input-event-daemon`**,
  `[ "$1" = start ] && [ -x <our script> ] && <our script> start`, above that script's own
  `|| exit 0` guard (`standalone/boot_hook.py`). His call on 2026-11-30, `S99input-event-daemon`
  over `S90lmd`: Bespok3d's `exec` sits at the top of `S90lmd` (whichever line comes first wins,
  and Bespok3d's cleanup may restore that file), and a line there sits in the screen's start.
  The installer refuses, before anything changes, if the script is missing or not a shebang plus
  `case "$1" in`; the uninstaller removes the marked line, back to the byte. **Passed on a stock U1
  (measured, 2026-11-30):** 0.0.18 installed over 0.0.17, the line at line 2, a reboot, and the
  service was listening a few seconds into the boot with its pid file in `/run`, nothing
  started by hand. **Uninstalled on a stock U1 the same evening, after Bespok3d had been enrolled
  on it (measured):** both `printer.cfg` files went from 33,196 to 33,155 bytes (stock plus
  Bespok3d's include, as on his first U1), `S99input-event-daemon` and the `fluidd` site lost
  our lines and kept nothing else of ours, Bespok3d's `S90lmd` hook and include stayed. The
  booth script's snapshot then lists `S99input-event-daemon` as MODIFIED: it reports any file
  present in the write layer, and the edited copy stays there with the stock text.
- nginx: one include line for the placed location file itself,
  `/userdata/layer-intervalometer/files/etc/nginx/locations/layer-intervalometer.conf`, in the
  `fluidd` site, then a reload, after `nginx -t` passes; if it does not, the line comes out again.
- **The installer turns the write layer on itself** (decided 2026-11-27), after a yes from the
  user: the Wi-Fi config to `/userdata` as above, then the flag. Whether a reboot is needed
  before the files go into `/etc` is still open 11 of section 10: the script says the flag only
  matters at the next boot, which would let one run do everything, with a reboot afterwards only
  to prove the start at boot.
- Getting the tarball onto the printer: scp from the user's computer. A download on the printer
  itself (curl, or Python's own) is possible if the certificate check passes; that would make
  the install one line typed on the printer.
- Root over SSH is how it is run; the U1 adapter's default user is `root` (read), and his U1
  asks for root's password.
- **To confirm on the second U1** (stock, no Bespok3d): no `/oem/.debug`, `S90lmd` without the
  `exec` line, the `fluidd` site without an include, and the same tools.

**On a generic Klipper host (proposal, built on what Mauricio's Ender 2 Pro showed on 2026-11-27):**

What the Ender runs **(measured, read-only commands, 2026-11-27):** a Raspberry Pi 4 on Debian 12
(bookworm), aarch64, Python 3.11.2, the same minor version as the U1. Klipper and Moonraker run
as systemd services under the user `mauker`, who is in `dialout`; crowsnest and nginx run too.
`~/printer_data` holds `moonraker.asvc`, which lists other services already (crowsnest, sonar,
KlipperScreen and more). nginx serves one site, `sites-enabled/mainsail` (a link to
`sites-available/mainsail`), a single `server` block on port 80 with no `include` of its own;
the `apiserver` upstream is in `/etc/nginx/conf.d/upstreams.conf`, pointing at 127.0.0.1:7125,
so our location file works there as it is. Moonraker's `[authorization]` trusts 127.0.0.0/8 and
the private ranges and sets no `force_logins`, so the guard is transparent on the LAN, as on the
U1. The service's own query (`print_stats=state,filename,info` on loopback) answered `standby`
with layers null. `/dev/serial/by-id` held only the MCU, `usb-Klipper_stm32g0b1xx_...`, which the
service never opens.
With the ESP32-C5 dev board then plugged into the Pi (a data cable this time; the first one
carried power only and the board never appeared): `lsusb` showed `303a:1001 Espressif USB
JTAG/serial debug unit` and `/dev/serial/by-id` gained
`usb-Espressif_USB_JTAG_serial_debug_unit_<address>-if00` on `ttyACM1`, the prefix the service
already takes as a box **(measured)**. The Pi's webcam on the same hub dropped and came back in
the same second; most likely the cables were knocked while the board went in (Mauricio), to
watch.

**The service run by hand on the Ender (measured, 2026-11-27):** 0.0.8's `plugin/manifest.json`
and `plugin/files` copied to `/tmp`, started as `mauker` with no `sudo`, the manifest's arguments
and its files in `/tmp`, for 25 seconds. It listened on 127.0.0.1:8096 and found the box on the
C5 within half a second of starting (so the box program starts by itself on that board), firmware
0.1.0 with the bluetooth output; it still calls itself `esp32-s3`, the known label of
`box_main.py`. `/status` answered `moonraker: ok`, the print `standby`, the C5 as
`box-candidate` and the MCU as `klipper`. So on a Pi the service needs nothing but the user's
`dialout` membership and the install around it.

**Firing from the Ender, the same day (measured; the service run by hand from `/tmp` again, the
C5 on box firmware 0.1.1, his iPhone paired):** a test shot by curl answered `fired`,
`bluetooth: ok`, and the phone took the picture. Through an SSH tunnel the page itself worked
from the Mac: the test shot button and the free-running timer (2 asked, 2 confirmed, stopped from
the page). Then a print in time mode, every 10 s: 18 pictures by time about 10.03 s apart and
the frame at print end, "19 asked, 19 confirmed", every one taken by the phone. Two things it
showed:

- **Those files carried no layer numbers**: `SET_PRINT_STATS_INFO` 0 times in the 26 s cube, and
  the 10 minute cube that was printed reported none either (every time shot logged `layer
  None`). Per-layer mode would have shot nothing but the frame at print end there. A Voron cube
  sliced later does report them ("Layer 0 of 75" on the page), most likely sliced after he
  changed the slicer for Thermal Master; both cases stay covered.
  Time mode without layer numbers starts its clock with the print and so takes **no picture of
  the empty bed** (the first came 10 s in). The user guide has to say how to make a slicer write
  the layer numbers (he had to do the same for Thermal Master). **His call, the same day: time
  mode takes a picture right when the print starts** when no layer is reported (section 10).
- **The print was recorded as `interrupted`, not `complete` or `cancelled`**: it went from
  printing to standby between two readings. **He had cancelled it** (no filament loaded, the
  runout sensor switched off), so on this printer the `cancelled` state lasted under the 1 s
  between readings, where the U1 holds it until dismissed. The frame at print end was still
  taken; only the record names the wrong ending (section 10, still open 9).

The install there:

- Code in the user's home (`~/layer-intervalometer/`, as crowsnest and others do), data under
  `~/printer_data/layer-intervalometer/`, the log in `~/printer_data/logs/`, where Mainsail lists
  logs.
- A systemd unit running as the user that runs Klipper (read from `systemctl show -p User
  klipper`), `Restart=on-failure`. Installing it needs `sudo`.
- The service's name added to `~/printer_data/moonraker.asvc`, so Moonraker may restart it and
  Mainsail lists it.
- One include line inside the `server` block of the Mainsail (or Fluidd) site, then `nginx -t`
  and a reload; if the test fails, the line comes out again.
- Moonraker's `update_manager` entry: later.

**Written on 2026-11-27, not yet run on a printer** (`standalone/`, its `README.md` for users):

- Flat Python modules, standard library only, one concern each: where things go and which printer
  this is (`install_layout.py`), the command read from the manifest (`service_command.py`), the
  boot file from two templates (`boot_files.py`, `templates/`), starting and stopping
  (`service_control.py`), the nginx site and its line (`nginx_site.py`, `nginx_include.py`), the
  U1 write layer (`write_layer.py`), the code (`code_placement.py`), `moonraker.asvc`
  (`moonraker_services.py`), the steps (`install_steps.py`, `uninstall_steps.py`) and the two
  commands (`install.py`, `uninstall.py`, `standalone_cli.py`). `build_tarball.py` packs
  `plugin/manifest.json`, `plugin/files` and this folder without its tests into
  `dist/layer-intervalometer-<version>-standalone.tar.gz`.
- **The service's command comes from the manifest**, its two variables replaced by this install's
  folders; a variable the installer does not know stops it. So the `.b3` and the standalone
  install run the same command.
- **The order:** everything that can refuse without changing anything first (which printer,
  Bespok3d's copy, the manifest, the nginx site and its `apiserver`), then the write layer after a
  yes, stop a running copy, the code, the data folder, the nginx line (undone when `nginx -t`
  refuses), the boot file, `moonraker.asvc`, start. A refused nginx line leaves no boot file.
- **The U1 boot script** passes the service's words to `sh -c` as its own arguments, so no word is
  parsed twice. The first version put them inside a double-quoted string, where a word with a
  quote breaks the line; a run with BusyBox's `start-stop-daemon` caught it, and a test now runs
  the script for real where `start-stop-daemon` exists (not on a Mac).
- **The write layer is turned on in the same run** as the install, with no reboot between (still
  open 11): the Wi-Fi first, then the flag, the flag last so a failure leaves the layer to be
  wiped as before. **A printer with no saved Wi-Fi network anywhere** (a wired one) gets the
  flag alone, where Bespok3d's enrollment stops; there is no stale Wi-Fi config to keep
  (proposal, written so; his call).
- **Run again**, it updates the code and keeps `var/`; run from the installed copy, it keeps the
  code and redoes the rest, which is the repair after a firmware update.
- **The uninstaller** removes the boot file, the nginx line, the `moonraker.asvc` name and the
  code; the data stays unless `--remove-data`; on a U1 the write layer and the kept Wi-Fi stay.
- The gate runs ruff, mypy and pytest over it, shellcheck over the U1 template, and CI runs its
  tests. 33 tests: both kinds of printer from the real tarball, the nginx line (once, in the
  right block, undone on refusal), the write layer (screen Wi-Fi, a printer linked before, a wired
  printer), the uninstall, the tarball's contents and the boot script run for real.

**On the Ender 2 Pro, 2026-11-27 at night (measured, his output):** the 0.0.9 tarball built on the
Mac, copied, unpacked, `sudo python3 .../standalone/install.py`: it said Moonraker lists the
service once it restarts and that 0.0.9 is installed and running. `systemctl status` showed the
unit loaded, enabled and active, `python3` as `mauker`'s service with the manifest's command and
this install's folders. `/layer-intervalometer/health` answered `0.0.9`, `ok` through nginx,
from the printer and from his browser. The marked line is line 95 of `sites-available/mainsail`,
and `moonraker.asvc` lists the service. Not yet: a test shot (the C5 was not at hand).
**Reboot and uninstall, 2026-11-28 (measured, his output):** after `sudo reboot` the unit was
`active` by itself and `/layer-intervalometer/health` answered `0.0.9`, `ok`. Then
`sudo python3 ~/layer-intervalometer/standalone/uninstall.py` (over ssh it needs `ssh -t`, for
sudo's password prompt): it said the settings and the shot record are kept in
`~/printer_data/layer-intervalometer` and that the plugin is uninstalled. Afterwards systemd
could not find the unit, no file in `/etc/nginx/sites-enabled/` mentions the plugin, and the
data folder is still there, and `~/printer_data/moonraker.asvc` no longer lists the service.
**The standalone install has passed on the Ender** (the test shot is covered by the same plugin
code on the U1).

**0.0.18 with parking on the Ender (measured, 2026-12-01 and 2026-12-02, his output):**
`printer.cfg` before the install had sha256 `04de41e7...d76620`. Installed with yes to the park
question; the box (a plain XIAO C3 on box firmware 0.4.2, Bluetooth to his phone) was found and a
test shot fired. With no filament, a fake print stood in for a sliced cube
(`b3_shared/timelapse/fake-print/LI_fake_cube_10_layers.gcode`: homing, then 10 layers of a
30 mm square 5 mm above the bed, no heater, extruder or fan; each layer change carries
`LI_PARK_SHOT LAYER=k-1` then `SET_PRINT_STATS_INFO CURRENT_LAYER=k`, as his slicer writes them,
and the end carries the End G-code line `LI_PARK_SHOT LAYER=10`). Park spot left automatic
(`park_x` and `park_y` at -1). Result: 11 asked, 11 sent, 0 missed on the page; 11 photos on the
phone; the head seen parking each time; no "without parking" line in the log; the macro's
`shot_requests` 11 and `parked_layer` 10 (the end frame parked). Then `uninstall.py`: the park
macro taken out of `printer.cfg` and Klipper restarted, settings and shot record kept;
afterwards `printer.cfg` had the same sha256 as before the install, systemd reported the unit
`inactive`, and neither `printer_data/config` nor `/etc/nginx/sites-enabled/` mentioned the
plugin. **The standalone install with parking has passed on the Ender.**
- What the MCU is called does not matter for safety: the service only ever opens a name that
  starts with one of the box prefixes of section 4.3, two Espressif names and a MicroPython one,
  and never a name containing `Klipper` (read, `serial_devices.py`).

**Tests on hardware (decided 2026-11-27):** the second U1 (Snapmaker's, due 2026-11-30 or
2026-12-01), stock and without Bespok3d, before anything else goes on it; and the Ender 2 Pro.

**The USB camera companion in the standalone install (his rule of 2026-12-09, "the standalone
walks together with Bespok3d"; written 2026-12-10 for plugin 0.4.2, not yet run on a printer).**
The companion had been added to Bespok3d alone, so a standalone install could not fire a camera on
USB. Now the tarball carries `usb/` (its manifest and `files/`, and its gphoto2 wheel, which the
release build downloads pinned from its `requirements.txt` as the builder bakes it for the `.b3`;
the wheel is not in the repo). The installer asks for it like the park macro, yes by default, and
settles before changing anything whether it can go: a U1 only for now (his call: elsewhere the
service runs as the Klipper user, who cannot open a USB camera without a udev rule; a rule is the
later option b), no copy of it from Bespok3d, a wheel in the download, and the printer's Python
fitting the wheel's tags (asked of `python3`: a stock U1 answered 3.11.8 on `aarch64` and had `venv`,
2026-12-10, read-only). It places the code in `/userdata/layer-intervalometer-usb/`, makes a venv
with `--without-pip` and unpacks the wheel into its `site-packages` (no pip on the printer, as
under Bespok3d), writes `S95layer-intervalometer-usb` from the same U1 boot template and adds a
second marked line to `S99input-event-daemon` (one line per boot file; the uninstall removes every
marked line). The uninstall stops it and removes its folder, environment and log with it. A test
holds every package of the repo to the tarball (`CARRIED_PACKAGES`, `LEFT_OUT_PACKAGES`). *To
measure:* on a U1 with neither Bespok3d's plugin nor its companion, the install, a test shot with
a camera on USB, a reboot, the uninstall; and whether gphoto2 unpacked from the wheel imports.
Later: other hosts with a udev rule; a pip fallback where the wheel does not fit.

### 4.10 Parked shots and the video length (parked shots written as 0.0.14, the video length as 0.0.15, on 2026-11-29; neither yet on a printer)

**User story:** as someone filming a print, I want the head moved out of the frame for each
picture, and to choose how long the video is rather than how often to shoot, so the timelapse
shows the part growing and not the head wandering over it.

**His calls (2026-11-29):** parked shots before the fund, artefacts allowed at first (section
10); shots only at layer changes, so a print gives at most its layer count of frames; **the
service may set a variable on its own park macro** (asked that night: the other choices were a
number typed into the slicer line, or parking on every layer). That is the one exception to "it
never sends G-code" in section 4.3, and it is narrow on purpose: only `SET_GCODE_VARIABLE` on
the plugin's own macro, nothing that moves, heats or changes the print.

**The shape (proposal):**

- **The slicer calls the macro at every layer change**, from Snapmaker Orca's printer setting
  "Timelapse G-code" (the field is there, empty by default; his screenshot of 2026-11-29):
  `LI_PARK_SHOT LAYER={layer_num}`. The placeholder name is read, not yet seen in a sliced file.
  With nothing armed the macro does nothing at all, so a file sliced with the line prints exactly
  as before when the plugin is off, absent or broken.
- **The service arms one layer at a time.** The macro holds `park_at_layer` (-1, disarmed). When
  a shot is due the service sets it to the layer that should be parked: the next due layer for
  every N layers and for a chosen video length, the next layer for time mode once a picture falls
  due. The macro parks when `LAYER` reaches it, then disarms itself. So one write per shot, every
  shot mode works the same way, and a service that dies mid-print costs at most one park without a
  picture (the earlier idea, one "every N" set at print start, would keep parking a stale N).
- **What the macro does when armed:** save the G-code state; retract and lift by its own
  settings; move to the park position; **`M400`**, so the head has arrived before anything is
  counted (a `SET_GCODE_VARIABLE` runs when it is read, ahead of the queued moves); bump
  `shot_requests`; dwell; return with the saved state and unretract. Everything it uses is stock
  Klipper (`gcode_macro`, `SAVE_GCODE_STATE`, `RESTORE_GCODE_STATE`, `G4`, `M400`).
- **The service fires on the bump, not on the layer change**, while parking is on: it reads the
  macro's variables in the same query as `print_stats`, and polls faster (0.25 s, proposal) while
  a parked print runs, so the dwell can stay short. The empty bed at the start and the frame at
  the end stay as today. The dwell is the time from the bump to the picture: up to one poll, the
  box's fire, the camera. Proposed default 1.5 s, to be measured on the D7000 by cable and
  infrared and on a phone.
- **The video length planner:** the page asks for seconds of video and frames per second; the
  service reads the file's layer count and estimated time from Moonraker's file metadata (a read)
  and works out the spacing, every N layers, and says before the print how long the video will
  be, and when the print has too few layers for the length asked.
- **Placed by the plugin:** a Klipper config file with the macro (class `klipper-config`, as the
  tag plugins do, with a Klipper restart on install). The standalone install has to add it and its
  include itself (not written; section 4.9 places no Klipper config today).
- **Refusals that stay:** no write while Moonraker or Klipper is not ready; a failed arming is a
  missed shot with its reason ("parking is not set up on this printer" when the macro is absent);
  nothing is armed when Take pictures is off.

**Why the service sets it and not the slicer (his reason, 2026-11-29):** nobody has to reslice
to change how often the head parks or where; a change is made on the plugin's page, not inside
the slicer. The slicer line is written once per printer profile.

**Found on 2026-11-29 (measured on his U1 and the Ender, and read from a cube he sliced in
Snapmaker Orca with the line in "Timelapse G-code"):**

1. **Axis limits:** U1 X 0 to 271, Y 0 to 335, Z -6 to 275; Ender 2 Pro X 0 to 165, Y -5 to 165,
   Z -5 to 182 (`toolhead` `axis_minimum` and `axis_maximum`). The park position comes from the
   page and is checked against these before it is armed.
2. **No name clash:** no `gcode_macro` starting `LI_` on the U1. The U1's own timelapse is
   `TIMELAPSE_START` and `TIMELAPSE_TAKE_FRAME`, commands of Snapmaker's firmware, not macros; the
   stock profile calls `TIMELAPSE_TAKE_FRAME` in its "Before layer change G-code". Ours sits beside
   it. Snapmaker also has `MOVE_TO_XY_IDLE_POSITION_EXTRUDER` (where it goes is not known yet).
   Whether the U1's own timelapse records is not up to the G-code: it is the print preference
   `print_task_config.time_lapse_camera`, set when the print starts (the touchscreen's box, or
   `SDCARD_PRINT_FILE_WITH_PARAMETERS ... TIME_LAPSE_CAMERA=`), and Snapmaker's commands do nothing
   when it is off; a print started from Fluidd runs with the preference as it stands, read `false`
   when idle **(read: the Print Scheduler's notes, confirmed on his U1 on 2026-09-20)**. The
   `u1-force-macros` plugin's `force-timelapse` makes it record regardless. So the slicer's own
   timelapse setting does not switch the built-in camera off (his note, 2026-11-30).
3. **Where Snapmaker Orca puts the line** (the 6-layer cube, `time_lapse_gcode`, `timelapse_type
   = 0`): once per layer change, 6 calls for 6 layers, `LAYER=0` to `LAYER=5`. Each comes after
   the "Before layer change G-code", **after the retraction and the wipe** (1 mm in all on this
   profile), and before the "After layer change G-code" that sets `CURRENT_LAYER={layer_num+1}`,
   with Z still at the layer just finished. `LAYER=0` comes before the first layer is printed, so
   it is the empty bed; `LAYER=k` comes after k layers, which is the service's own numbering
   (`print_stats` `current_layer` is k at that moment). There is no call after the last layer:
   the frame at print end covers it. After the line the slicer travels to the next layer's start
   with its own Z hop and unretracts (`G1 E1`). **So the macro does not retract or unretract**
   (that would double it); it lifts Z, parks, and comes back to where it left with
   `RESTORE_GCODE_STATE MOVE=1`, then the slicer carries on as if nothing happened. A slicer that
   does not retract first is not handled (to say in the guide).
4. Moonraker's `/printer/gcode/script` over loopback without a key: not tried yet. Moonraker
   trusts a client by its address for every endpoint (read), so it is expected to work like the
   reads; the first `SET_GCODE_VARIABLE` on the macro will show it.

**The park spot (his call, 2026-11-29): the back of the bed by default**, out of the way of a
camera at the front, and a page setting. On the U1 it has to stay clear of the tool docks: Y goes
to 335 while the bed is smaller, so where the dock zone starts is read off the printer before a
default is written (proposal: X at the middle, Y at the back edge of the print area).

**Read off his U1 the same night (`configfile` settings):** the four tool docks are at Y 332.2
(`xy_park_position` X 35, 102.7, 170.2 and 237.7); Snapmaker's own idle line is Y 250
(`y_idle_position`, and `safe_move_y_pos` of `homing_xyz_override`); the bed mesh spans 3 to 267
in X and Y; Snapmaker's own park macro variables sit at X 30, Y 30 with a 5 mm lift. So the
back of the bed is Y 267 at most (the mesh's own reach, well short of the docks); proposed
default: X at the middle of the X axis, Y at the bed mesh's back edge, lift 2 mm, checked
against the axis limits before arming.

**Found while placing the macro (read, the daemon's `core/packages/print_guard.py`):** a plugin
whose install restarts Klipper is refused while a print runs, and every install or update of it
restarts Klipper. Today this plugin restarts only the web server (a test holds that), so it
installs and updates during a print. Shipping the macro in it would change that. To ask him.

**Parking over the prime tower (his idea, 2026-11-29 night; a proposal, nothing built):** on a
print with a prime tower, park over it, so a drop of ooze lands on the tower and not on the
part. Read from his single-colour cube: Snapmaker Orca writes `; enable_prime_tower = 0` or `1`,
`; wipe_tower_x = 13`, `; wipe_tower_y = 135`, `; prime_tower_width = 30` and
`; wipe_tower_rotation_angle = 0` in the config block at the end of the file. The tower's depth
is not among them (it depends on the purge volumes); a multi-colour file is needed to see the
tower's own lines (`;TYPE:Prime tower` or similar) and read its footprint from them. The service
could read the file's tail from Moonraker's file endpoint (a read) at print start, and park over
the tower when there is one, at the back of the bed otherwise, as a third choice of spot on the
page. Still the macro's lift above the current layer, so the tower's top is never touched.

**Read from his 4-colour eagle (2026-11-29 night, `b3_shared/timelapse/eagle_PLA_12h57m.gcode`,
600 layers, 757 tool changes):** `enable_prime_tower = 1`, `wipe_tower_x = 13`,
`wipe_tower_y = 214.5`, `prime_tower_width = 30`, rotation 0. The tower's own lines sit between
`; WIPE_TOWER_START` and `; WIPE_TOWER_END` (after `;TYPE:Prime tower`), on every layer, tool
change or not. Its extruding moves span X 13 to 44, Y 214.5 to 247 on later layers (so about 32 mm
deep, not the width), and X 8 to 51.5, Y 209.6 to 254.7 on the first (its brim); the centre is
about X 28, Y 231 either way. In each layer `LI_PARK_SHOT` comes first, at the layer change, then
the tower and the tool changes: a park happens over a tower already printed to the current
height. The tower is not an object to exclude (only the model has `EXCLUDE_OBJECT_DEFINE`).
So the centre is best read from the first tower block near the top of the file (line 601 here),
not from the settings alone; the head of the file is a small read. Single colour: to find out
whether this Snapmaker Orca builds a tower with one filament.

**Single colour, measured the same night (`b3_shared/timelapse/Cube_PLA_13m0s.gcode`, 135 layers,
one filament, Prime tower ticked in the process settings, his screenshot):** the exported file says
`enable_prime_tower = 0`, has no `WIPE_TOWER_START` and no `;TYPE:Prime tower`. Snapmaker Orca
drops the tower for a single filament, so there is no tower to park over on such a print. Left
for one filament: the back of the bed (built), a named "park pillar" the user adds, found
through Klipper's `exclude_object` list (each object's name and centre, live, no file read), or
on the U1 a spot off the bed such as the purge area Snapmaker's own `MOVE_TO_DISCARD_FILAMENT_POSITION`
goes to (position not read yet). His call pending.

**Two colours, measured the same night (`b3_shared/timelapse/Cube_PLA_29m11s.gcode`, 135 layers,
the colour changing once, `T1` to `T0` at layer 100):** the tower is printed on layers 0 to 100
only, up to Z 20.25, while the part goes on to Z 27.05. **Snapmaker Orca stops the tower at the
last tool change**, so on the last 34 layers there is no tower under the park spot: nothing to
catch the ooze, and the head is lowered no further than its 2 mm lift above the part's layer,
while the tower's top is 7 mm below. The tower also sits where the slicer put it, here beside
the part (X 13 to 42, Y 135 to 165), so a camera at the front may see the head over it. So
parking over the tower holds only up to its last layer, which can only be known by reading the
whole file (1.5 MB here, 90 MB for the eagle) or by watching for the tower's lines, and the spot
for the layers above has to be another one. **His call (2026-11-29 night): parking over the
tower is dropped for now**; the back of the bed stays the default. He will ask Snapmaker about a
smooth timelapse option in their slicer (a tower kept to the top, a park at each layer), which
their own built-in camera would gain from too. Next: the cube test, on a taller cube.

**What 0.0.14 is (written 2026-11-29, not yet on a printer):**

- `park-macro/`, the package `layer-intervalometer-park` 0.0.1: the macro only, class
  `klipper-config`, restarting Klipper on install. The plugin keeps restarting only the web
  server (his call that night: the macro in a companion package, so the plugin updates during a
  print as before).
- The service reads the macro's `park_at_layer`, `shot_requests` and `parked_layer` in the same
  query as `print_stats`; arms one park at a time with one script (`SET_GCODE_VARIABLE` lines
  only, the layer last); polls every 0.25 s while armed; fires on the count going up, with the
  layer the macro parked at. A park the print passed, a macro gone or reset, no macro, an
  unreadable reach, a spot out of reach or a refused arming: the picture is taken at once where
  the head is, and the plan card says why. At each print start a park left armed is disarmed.
- Settings: `park_for_shots` (off), `park_x` and `park_y` (-1: automatic), `park_lift_mm` (2),
  `park_dwell_s` (1.5). Travel 150 mm/s, a constant for now. **Changed 2026-11-30 (his ask, the
  park felt slow on his U1; the cube's G-code had the first layers at 500 mm/s/s, the rest at
  10,000, travel 500 mm/s in the profile):** park package 0.0.2 moves at the printer's own
  `[printer]` `max_velocity` and `max_accel` (read from `configfile.settings`), with
  `ACCEL_TO_DECEL` at half on a Klipper whose toolhead still has `max_accel_to_decel`, and puts
  the toolhead's limits from before the call back after the return move. **His U1 (measured, the
  same day):** `[printer]` 500 mm/s and 20,000 mm/s/s; its toolhead has no `max_accel_to_decel`
  (Moonraker answered null), so the macro leaves that alone there, although Snapmaker Orca's
  G-code still sends `ACCEL_TO_DECEL`. `travel_mm_s` stays declared, 0 by default meaning the
  printer's own; plugin 0.0.16 no longer sets it, 0.0.14 and 0.0.15 still set 150 and get it.
  Not yet on a printer.
- **The parked cube on his U1 (measured, 2026-11-30, park 0.0.1, the D7000's NEFs read):** 31
  pictures, layer frames 0 to 29 each with the head parked
  at the back and sharp (still when the shutter fired), the framing steady, no blob or string on
  the top. Seen on the U1's own camera: about 0.8 s out, 2.2 s held, 0.8 s back per park on
  layers 8 and 9. **The end frame was wrong:** taken at `complete`, after Snapmaker's end G-code
  had dropped the bed, it showed the back of the printer; the top layer was in no picture.
- **The end frame parked (plugin 0.0.17, his call the same day; passed on his U1, below):** with parking and the frame at print end both on, on the top layer (`print_stats`
  layer equal to the layer count) the service arms the macro for the layer count, unless a park
  is armed already (with every layer, the top layer's own park is armed for that same number).
  Only the End G-code line `LI_PARK_SHOT LAYER={total_layer_count}`, at its very top, calls it:
  on Snapmaker Orca's cube the last layer has retracted 1.2 mm and wiped before the End G-code
  begins, as at every layer change. The park there is the print's last picture, recorded as the
  last shot; a print that completes after it gets no second end frame. Without the line the
  armed park never comes: the end frame is taken at the print's end as before, and the plan card
  names the missing line. A print cancelled or failed never reaches the End G-code, so its end
  frame is as before. **The second cube (green, same day, park 0.0.2):** the End G-code line
  fired the park and the finished cube was taken parked, but the plugin on the printer was a
  0.0.16 built before this change (same version number), so it logged `layer 30 shot` and then
  took its own end frame at `complete` too, after the bed had dropped. Moved to 0.0.17 so the
  build with it is told apart. **0.0.17 passed on his U1 (measured, same day, the third cube,
  JPEGs from the D7000):** 31 pictures, the empty bed, 29 layer frames and the finished cube,
  every one parked; no frame after the bed dropped.
- **Print sequence "by object": not tested, not supported for now (his call, 2026-11-30).** It
  prints each part to the top before the next, so `print_stats` layers and the Timelapse G-code's
  `{layer_num}` repeat per part (read: how the slicers sequence it, not measured), and the shot
  policy and the parks, which expect layers to rise, would follow the wrong layers. The page, the
  guide and both READMEs ask to keep "by layer". The End G-code line goes above Snapmaker's
  `{if print_sequence == "by object"}` block all the same, since that block moves the head.
- **To test on his U1:** install the park package (Klipper restarts), then 0.0.14; the cube with
  the slicer line, per layer, parking on; then the line removed (pictures where the head is, the
  reason on the page); the dwell against the D7000 by cable and infrared.
- Not built yet: a time mode test on a printer.
- **The standalone install places the macro (written the same night, tested on pretend
  printers only; his calls: asked with yes as the default, `--park` / `--no-park`, `--yes` for
  both questions; the installer restarts Klipper itself):** the tarball carries the park
  package's own file as `park/layer-intervalometer-park.cfg`. With a yes, before anything
  changes, it needs `printer.cfg` and asks Moonraker (`curl`, loopback) whether a print runs;
  printing, paused or no answer refuses the whole run. After the service starts it places the
  file beside `printer.cfg`, adds `[include layer-intervalometer-park.cfg]` above the SAVE_CONFIG
  block in `printer.cfg` and, on a U1, in the firmware's copy under
  `/home/lava/origin_printer_data/config` (restored over the live one at boot while Advanced mode
  is off, handoff file 04), and restarts Klipper through Moonraker only when something changed.
  The uninstall takes the lines and the file back out (the config comes back byte for byte) and
  restarts Klipper, refusing first while a print runs. **Both paths exist on his U1 (measured
  2026-11-29 night):** `/home/lava/printer_data/config/printer.cfg` (33155 bytes) and
  `/home/lava/origin_printer_data/config/printer.cfg` (33121 bytes), both `lava:lava` 0644. The
  34 bytes between them match Bespok3d's own include line and its blank line, in the live file
  only. Edits keep each file's owner (written in place); the macro file is placed by root,
  readable by Klipper's user. **The Ender too (measured the same night):**
  `/home/mauker/printer_data/config/printer.cfg`, `mauker:mauker` 0644, includes of its own
  (`timelapse.cfg` of moonraker-timelapse, `macros/*.cfg` and others), the SAVE_CONFIG block at
  line 113; ours goes just above it.

**What 0.0.15 is (written the same night, not yet on a printer):** a third shot mode,
`video-length`, with `video_length_s` (10) and `video_fps` (30). `video_length.py` turns it into
every N layers for the print at hand from `print_stats` `total_layer` (the slicer's
`SET_PRINT_STATS_INFO TOTAL_LAYER`, so no new read): N is whichever of the two whole numbers
around layers / (frames less the empty bed and the end frame) comes closer to the frames asked;
before the count is known, every layer. The 600-layer eagle at 10 s and 30 fps: every 2 layers,
302 pictures, 10.1 s; the 6-layer cube: every layer, 8 pictures, shown as short. `/status`
carries `video_plan`; the plan card shows it under the row. Works with parking unchanged (the
shot policy sees every N layers). Note, true of 0.0.14 too: with parking on, the last layer's
park is never reached (the slicer calls the macro at layer changes only), so that picture is the
frame at print end.

**The macro arms itself (plugin 0.1.0 and park 0.1.0, written 2026-12-05; tested with pretend
readings and the macro's template rendered as Klipper does; measured on his U1 the same evening:
a 27 mm cone, 133 layers at 0.2 mm, every layer, parked, Nikon D7000 on the cable, the slicer's
slow-down for cooling off so the tip's layers took a second or two: 134 asked, 134 sent, 0 missed,
a picture of every layer to the tip and the end frame, the head parked at each).**
*Measured on the Christmas tree (2026-12-05, 449 layers, every layer, parked, D3100 on the cable):*
430 pictures, 20 shown missed as "a layer came and went between two looks"; the plugin's log
names 21 layers without a picture, all at the top: every other one from layer 422, then layers 439
to 449, which printed in about 8 s together. *Cause (read from the code):* the follower took each
parked picture and then armed the next park through a Moonraker script, which Klipper runs only
after the parking macro has finished its wait, while no reading was made; a layer shorter than
that passed its `LI_PARK_SHOT` call unarmed. *Fix:* two new macro variables. `park_every` (0, the
default, parks once per arming as before) makes the macro set `park_at_layer` to the next due
layer, `(layer // park_every + 1) * park_every`, each time it parks; `shots_taken` is the service's
count of parks it has taken pictures for, written after each picture from a thread of its own
(`background_scripts.py`), so no reading waits on Klipper's queue. The macro arms itself again only
while `shot_requests - shots_taken` is under 3 (`PARKS_AHEAD_AT_MOST`), so a service that stopped
costs at most 3 parks. The service arms once per run of layer pictures, re-arms when the macro has
stopped, disarms the macro when the print ends or when pictures or parking are switched off, and
on the top layer replaces a park set past it by the end frame's (every N can step over the End
G-code's call). A reading that finds more parks than one counts the others as `park-unseen`; layers
no reading saw cost no frame while the macro arms itself, so they are no longer counted as
`layer-unseen`. Time pictures, the end frame, and a macro older than 0.1.0 (no `park_every` in the
query's answer) are still parked one at a time; with an older macro the plan card says to update
it. The cost, accepted: every due layer gets its park, so a print of very short layers takes about
3 s longer per due layer than before (on the tree's top, about half a minute).

**The built-in timelapse, parked (plugin 0.3.0 and park 0.3.0, written 2026-12-08; the macro's
template rendered with pretend printers in a scratch check, the service tested with pretend
readings; not yet on a printer).** *Why:* a tester (Discord, 2026-12-08) and he wanted the U1's own
camera timelapse parked too: its frames show the head anywhere. *His rule (2026-12-08):* if a print
has the built-in timelapse on, never get in its way, so its video gets every frame it gets today
whatever this plugin is doing; and with parking on, take its frames parked, at the same spot every
layer. *Read on his U1 the same day (read-only; raw outputs in `b3_shared`,
`u1-timelapse-module-20261208.txt` and `u1-camera-latency-20261208.txt`; Snapmaker's code read,
never copied):*

- `TIMELAPSE_TAKE_FRAME` is Snapmaker's Klipper module `klippy/extras/timelapse.py`, not a macro.
  It sends `camera.take_a_photo` over MQTT to the `unisrv` service and returns at once, with no
  answer awaited. It runs when Klipper reaches it in the file, ahead of the motion queue: why the
  stock frames, called from "Before layer change G-code" with nothing to wait for the head, jump.
- It drops a request within 1 s of the last one (monotonic time when it runs), and does nothing
  unless `is_active` (set by `TIMELAPSE_START` when the print has `time_lapse_camera` on) and
  `time_lapse_camera` are both true. `DEBUG=1` takes one regardless and saves it to
  `/userdata/gcodes/pictures`. `TIMELAPSE_IGNORE IGNORE=1` blocks every frame until the print
  starts or stops: not a way to skip one.
- Klipper's object `timelapse` has `is_active` in its status (Moonraker answered
  `"timelapse": {"is_active": true}` during a print); any other printer has no such object.
- *Measured:* `unisrv.log` shows 59 to 273 ms from request to saved frame (median 227 ms, 12
  samples from one print).

*What 0.3.0 is (written, not yet measured):* `LI_PARK_SHOT` takes the built-in frame itself. On a
printer whose `timelapse` object records (`"timelapse" in printer and printer.timelapse.is_active`
in the macro's Jinja), a call that parks (a picture due, or the new `park_for_builtin` at 1 with a
spot given) sends `TIMELAPSE_TAKE_FRAME` after its `M400`, with the head at the spot; a park for
the built-in frame alone is not counted in `shot_requests` (the service fires the box on that
count) and waits `builtin_dwell_ms` (500, the latency above with margin) instead of `dwell_ms`. A
call that does not park takes the frame in place with no `M400`, exactly what the stock line does.
On a printer without the object the macro never names the command (an unknown command stops a
print) and renders as 0.2.0 did. The service holds `park_for_builtin` (only on a macro that
declares it, which the poll's answer shows) at 1 with the spot and the lift while a print with
parked pictures on is active, and at 0 otherwise: compared with the macro's own value at each
reading, so a flag left up by a print the service did not see end, or a switch flipped mid-print,
is put right by the next reading. The poll also asks for `timelapse=is_active`, for the plan card
only. *The slicer:* keep `LI_PARK_SHOT LAYER={layer_num}` in Timelapse G-code and take the stock
`TIMELAPSE_TAKE_FRAME` out of Before layer change G-code; kept, nothing is lost (on unparked layers
the 1 s rule drops the second request; on parked layers the stock request comes first and wins, so
that frame is not parked). The End G-code's `LI_PARK_SHOT LAYER={total_layer_count}` takes one
more built-in frame, of the finished print. *The cost:* every layer parks while the built-in
timelapse records, about 4.5 s a layer since 0.3.2 (300 layers, about 23 minutes; an estimate, not yet timed on a print); the plan card says so. *Not
done:* a way to park the built-in frames with no box and no USB camera other than switching Take
pictures on and reading every layer's picture as missed; the slicer's own smooth timelapse mode,
when it is public, is to be left alone.

*Measured on his U1 the same evening (park 0.3.0 without the settle, a 15-layer cube, every 2
layers, a servo box):* the flag went up (the head parked at every layer), all 16 built-in requests
reached unisrv (1003 to 1019 in `unisrv.log`), and each request came 1.4 to 1.8 s before the box's
shot was logged on the same layer, so after the macro's `M400`. Yet the 15 layer frames showed the
head a few millimetres apart from one another, three of them blurred: the head still moving. unisrv
logs each capture as `mode=STREAM`, a frame of the camera's live stream saved 210 to 230 ms after
the request. *What followed (the same evening, read with care: the first reading was wrong):*

1. Idle, the head moved fast from X 30 to X 240 at Y 267, `M400`, a `G4` of 0 to 1500 ms, then
   `TIMELAPSE_TAKE_FRAME DEBUG=1` (frames in `b3_shared/timelapse/builtin-lag-test/`). With no
   pause the frame showed the head halfway, the others at X 240. Read at first as a stream lag of
   0.3 to 0.5 s, and a 600 ms `G4` went into the macro. Wrong twice over: each of those runs
   started with the head at X 240 already, so a frame from before the move looked the same; and a
   `G4` only adds time to the motion queue, so the next command runs at once and the 600 ms held
   nothing back. A print with it (0.3.1) looked as before.
2. Idle, a 10 s move then `M400` then a frame: the frame came at the script's end with the head at
   rest. Then three frames, each after a long rest or straight after a fast move: all on time. So
   `M400` holds the request back, and idle the camera's picture is current.
3. The stock profile's `DEFECT_DETECTION_DETECT` takes its own picture (`/tmp/printer_detection.jpg`,
   no `camera.take_a_photo` request, so not held to the 1 s rule) about 3 s before each frame. A
   cube with it taken out (`b3_shared/timelapse/Cube_PLA_3m24s_no-detect.gcode`) gave frames of the
   head on its way to the spot, blurred, instead of at the layer's end: better, but not parked.
4. The same cube with `builtin_dwell_ms` set to 3000 mid-print: the odd layers' frames showed the
   head sharp at the layer's end, not at the spot where it then stayed 3 s. So the picture is not
   late: during a print, a frame asked for once the head is at rest shows the head as it was up to
   about a second before. Why it differs from idle is not known (the recording timelapse, or the
   camera's load, are guesses).

*Fix (park 0.3.2 and plugin 0.3.2; 0.3.0 and 0.3.1 were not published):* `builtin_settle_ms` (1500) as a real
wait, `G4` then `M400`, between the park's `M400` and `TIMELAPSE_TAKE_FRAME`, only while the
built-in timelapse records, so a printer without it and a park with it off are unchanged. The cost
of a built-in park goes to about 4.5 s a layer. **Measured 2026-12-09:** the stock cube, defect
detection on, every 2 layers: all 17 built-in frames show the head sharp at the spot. Whether
less than 1.5 s would do is not measured. **Since plugin 0.5.0 (his call, 2026-12-09)** the
settle is a page setting, `builtin_settle_s`, from 1.5 s (the measured floor; the page never
goes below it) to 10 s, set with the spot and the lift when a print starts parking for the
built-in timelapse (`builtin_parks_script`). The macro has declared the variable since park
0.3.0, so no new park package is needed.

**Slicers number the call differently (read 2026-12-09; written as park 0.3.3 and plugin 0.3.3,
measured on his U1 the same day).** A tester's prints with mainline OrcaSlicer took every picture unparked
("the print passed the layer without parking"), then all but the first with `LAYER={layer_num +
1}`. Read in two 15-layer cubes sliced for the U1 with the same Before and After layer change
G-code and `timelapse_type = 0`: Snapmaker Orca 2.4.2 (`b3_shared/timelapse/Cube_PLA_3m24s.gcode`)
writes the Timelapse G-code inside the layer change, after `;BEFORE_LAYER_CHANGE`, with the layer
about to start (`LAYER=0` before anything is printed, then before `CURRENT_LAYER` goes up), so the
call between the printer's layers k and k+1 says `LAYER=k`; mainline OrcaSlicer 2.5.3
(`b3_shared/timelapse/Cube_PLA_1.8g_3m11s.gcode`) writes it at the end of the layer, after
`EXCLUDE_OBJECT_END` and before `;LAYER_CHANGE`, with the layer just printed, so the same call
says `LAYER=k-1`, and there is no call before the first layer. Armed by the printer's layer
number, the park waited for a number that came one call late, and the service gave it up when
the printer's layer went past. *The fix:* the macro notes each call's LAYER in `called_layer`,
last, after the count; the service resets it to -1 when a print starts, holds a noted call higher
than the printer's layer as left from an earlier print, and arms for the call after the latest
(`parked_shots.py` `macro_layer_for`), the end frame still for `{total_layer_count}`. A park is
given up when a later call went by without it, or, with no calls (the line missing), once the
printer is two layers past. An older macro is armed as before. *A parked picture is recorded at
the parked call's LAYER*, as before: a first build recorded the printer's layer instead, and his
mainline print (2026-12-09, 09:24) showed why not: the macro's `G4` dwell does not hold back the
next lines, so `CURRENT_LAYER` has already gone up when the count is read, and every picture was
labelled one layer on (2, 4, ... 14, then 15). In a mainline file the label is the slicer's
number for the layer just printed. That print also showed the parks themselves right (a park every
2 layers, no "passed the layer without parking") and the end frame unparked, as read below. *The end frame in a mainline file* (read in its cube resliced with the End line,
`Cube_PLA_1.8g_3m16sv2.gcode`): the top layer (`CURRENT_LAYER=15`) is reached before its own
call, `LAYER=14`, which comes eight lines before the End G-code's `LAYER=15`. Every 2 layers the
macro, parked at 14, arms itself for 16 and steps over the end; Snapmaker Orca's file has no call
of its own on the top layer, so there the existing rule (re-arm the end frame when the macro is set
past the top) already covered it. So on the top layer, with a park armed for a call before the end
that would arm itself past it, the service re-arms that park with a step of 1
(`lead_into_the_end`): it parks 14, then 15 as the end frame. *Measured (first build, mainline cube, 2026-12-09 09:24):* a park every 2 layers, none given up;
the end frame unparked. **Measured with the final 0.3.3 (his U1, 2026-12-09, servo box, every 2
layers, built-in timelapse off):** the mainline cube (`Cube_PLA_1.8g_3m16sv2.gcode`, 10:05 to
10:08) and the Snapmaker Orca cube (`Cube_PLA_3m24s.gcode`, 10:22 to 10:25) each gave parked
pictures labelled layers 0, 2 ... 14 and a parked end frame (`last shot (complete)`), with no
"without parking" in the log.

**Which built-in frames are parked, and the end park (plugin 0.6.3 and park 0.3.4, written
2026-12-13; the macro rendered with Jinja2 against pretend printers in a scratch check, the
service tested with pretend readings; not yet on a printer).** *Why:* a tester (2026-12-13) set a
picture every 5 layers with parking on and the U1's timelapse on, saw the head park at every layer,
and reported it as a bug; the page said so only in its park rows. He also saw the head go back to
the finished part after the End G-code's park, for nothing. *The choice* (his call, 2026-12-13): a
plan setting, `builtin_frames`, of three values. `every-frame`, the default, is the rule above.
`picture-layers` leaves `park_for_builtin` at 0: on a layer parked for a picture the macro is at
the spot anyway and takes the built-in frame there, after the settle (sent once a print, since only
`builtin_parks_script` sent it before); on the others the frame is taken in place, so the print is
not slowed. `in-place` sets a new variable, `builtin_in_place`, to 1: the macro takes the frame at
the top of the call, before any park, and never at a park, so the built-in video is the stock one.
The service holds both variables to the choice at every reading while a print with parked
pictures is active, and puts them back to 0 otherwise, as it does `park_for_builtin`. A macro
older than 0.3.4 does not declare `builtin_in_place`, and Klipper would refuse the script, so the
service never sends it there: `in-place` is followed as `picture-layers`, and the page asks for
the update. *The end park:* the macro knows the End G-code's call by `LAYER` reaching
`print_stats.info.total_layer` (the count the service reads too, so no new variable); after its
park it runs `RESTORE_GCODE_STATE` without `MOVE`, so the G-code state is put back and the head
stays at the spot. Klipper leaves the G-code position where the head is then, so the End G-code's
moves start from there. A file with no layer count (0) is never taken for one that ended, and the
calls at layer changes are all below the count in both slicers (read above), so only the End
G-code's call matches. *Also in 0.6.3:* the companion's report carries the latest shot the camera
on USB took (`last_shot`), and the page says when the small picture it shows is from an earlier
shot, 20 s after that shot; the print card says when the built-in timelapse records and links to
Fluidd's Timelapse page (`../#/timelapse`; Fluidd 1.38 routes by hash, read in its bundle).

**The way back after a park (plugin 0.9.0, park 0.4.0; his call of 2026-12-18, written the same
night).** His test print with colour changes had the prime tower placed
behind the part, to catch the ooze. In his video the head went to the spot, came back over the
part, and only then went to the tower: `RESTORE_GCODE_STATE ... MOVE=1` takes the head back to
where it left the print, and the slicer's own travel to the tower comes after. The drop landed on
the part. **Read in ten sliced files (`b3_shared/layer-intervalometer/timelapse/gcode/`, the cubes,
the tree and the eagle, 1,400 parks):** every park in the middle of a print is followed, within
its first two moves, by a Z move (Snapmaker Orca's spiral lift `G3 Z.. I.. J.. P1`, or a
`G1 X.. Y.. Z..`) and a travel to an absolute X and Y, before any extrusion; only the End
G-code's calls are not. So the macro's way back is not needed with Snapmaker Orca: with
`return_to_print` at 0 the macro puts the state back without moving (as for the end call since
0.3.4) and the head goes from the spot straight to where the next layer starts. **His call:
straight on is the default, back to the print stays a choice** (a slicer that extrudes right
after the line). The macro's own default is 1, so the package alone changes nothing; the service
holds the variable to the page during a parked print, as it does the built-in flags. **After a
review the same night:** straight on, the macro takes the lift off at the spot before it puts
the state back, so the head is at the height the slicer expects even for a slicer that prints on
with X and Y alone; a print in relative coordinates (G91) at the call goes back, since its next X
or Y would count from the spot; and the service never arms a park while the macro goes straight
on against the page or the spot (a setting not taken, Moonraker errors included), trying again at
each reading, and stops a self-arming macro meanwhile.
**One case held back:** the spiral lift is a full circle around where the head is, of radius the
Z hop over 2 pi tan 3 degrees (0.4 mm gave I -0.078 J -1.214, 1.22 mm), so straight on it
circles the spot and reaches up to twice that from it. A spot closer than 30 mm to an X or Y limit
goes back to the print instead, and the page says why (`park_way_back.py`). Mainline OrcaSlicer's
files were not read for this: the choice is there for them. **Measured on his U1 the same night:**
the tower print with 0.9.0 went from the spot straight to the tower (his word).

**Measured on a Snapmaker U1, 2026-12-23, with the macro as changed by the review** (a two-colour
cube, the tower between the part and the spot, a video tracked frame by frame): 51 parks for 51
calls; layers 1 to 25 went from the spot straight to the tower, 26 to 49, after the tower's end,
straight to the part, and the end call stayed at the spot. The lift came off at the spot before the
head left (looked at on three layers). 25 of 25 pictures over the cable, and 52 frames of the
built-in timelapse with the head at the same spot.

**Not every file goes straight (read in sliced files, 2026-12-23).** With a Z hop type of "Slope",
Snapmaker Orca's first move after the park is a `G1 X.. Y.. Z..` to a point up to 7.6 mm (the hop
over tan 3 degrees) from where the head left the print, and the travel to the tower comes after it:
spot, print, tower. The filament's own override wins over the printer's setting: every layer change
of a filament with "Slope" had the slope, and every one without the override had the spiral. The
macro cannot change the slicer's lines, so it is a setting to change (GUIDE section 9).

**The spot in use (0.9.1, a review, 2026-12-23).** A macro already set to park keeps its spot when
the page's changes mid-print. The room was checked for the page's spot alone, so a spot moved inward
from an edge turned straight on while the macro still parked at the edge, where the slicer's circle
could pass the limit. The service now reads the macro's `park_x` and `park_y` too and goes straight
on only if both have room. **Measured on a Snapmaker U1 the same day:** a print started with the spot
at X 20 and moved to the default after layer 3 still held `park_x` 20 and `return_to_print` 1 at
layer 8.

**A sacrificial part, for one colour (2026-12-23, measured on a Snapmaker U1).** Without a prime
tower the ooze needs somewhere else to land. A 20 mm cone and a 20 mm cube, the cube first in the
slicer's object list and between the cone and the spot: the slicer started all 100 layers on the
cube, the ooze built up on its corner nearest the spot, and the cone had none, only fine strings
from the trips between the two. With two objects on "Default" the list's order decided (read in
sliced files, 2026-12-18), but "Default" plans the shortest way between the parts, so the guide
sets the slicer's "Intra-layer order" to "As object list" (a review, 2026-12-23; not sliced yet). GUIDE section 9 says how.

**The room is an assumption (a review, 2026-12-18), and his call is to work it out next.** The
3 degrees is not read from anything: Orca's "Traveling angle" (`travel_slope`) sets it, and a
flatter angle, like a bigger hop, makes a wider circle. 0.9.0 keeps a fixed 30 mm, room for a hop
of about 5 mm at 3 degrees (his pick of the three offered; the others were reading the file now,
or straight on only at the default spot). **Next version (proposed, nothing measured):** at print
start, read the slicer's own settings from the file being printed, `z_hop`, `z_hop_types` and
`travel_slope` (Snapmaker Orca writes them in its config block, at the end of the file, as it
writes `wipe_tower_x` and the rest read in 2026-11), work out the circle from them, and go straight
on only when it fits inside the reach around the spot; a file without them, or a spiral the
plugin cannot size, goes back to the print. To measure first: whether Moonraker serves a part of a
file (a range read of the last few hundred KB), since a whole read is out of the question (the
eagle is 90 MB), and where the config block starts in a multi-colour file.

### 4.11 A webcam (plugin 0.7.0, his calls of 2026-12-14; step 0 measured, prints with 0.7.1, the stale snapshot fixed in 0.7.2)

**The story:** as someone with a USB webcam and no camera with a remote, I want the webcam to take
the picture at each shot, so that I can make the timelapse with what I have.

**Step 0, measured on a U1 with Camera HW Accel and Camera Controls, and on the Ender
2 Pro, 2026-12-14, with a Logitech C920 and a C270:**

- **Where a webcam shows up.** The U1's own camera pipeline is `video0` to `video17` (MIPI, CIF,
  ISP); the C920 took `video18` (index 0, the picture) and `video19` (index 1, metadata). The U1
  has no `/dev/v4l/by-id`. On the Pi the C270 was `video0`, with a by-id link. So a webcam is found
  by its driver, `uvcvideo`, and index 0, in `/sys/class/video4linux`, never by number.
- **What a webcam sends.** The C920: MJPG at every size up to 1920 x 1080 at 30 frames a second,
  H.264 likewise, YUYV only up to 1080p at 5. An MJPG frame is already a JPEG.
- **ffmpeg (4.4.4, on the U1):** a cold open and one 1080p frame in 0.62 s, but about 141 MB
  resident while it runs. Too much for a printer with 256 MB (an Elegoo Centauri Carbon) or 512
  MB (some QIDI printers), his call: not this way.
- **The kernel's video interface from Python's standard library** (a probe,
  `b3_shared/layer-intervalometer/webcam-step0/v4l2_one_frame.py`): 17.9 MB peak, of which 9.1 MB
  is Python itself and about 8 MB the two mapped buffers (`sizeimage` 4,147,200 each at 1080p);
  open and set up 0.25 s, ten frames 0.54 s, close 0.10 s. Every frame a whole JPEG with its
  Huffman tables, 303 to 316 KB, flat from the first frame (the camera had streamed a minute
  before; a camera cold for hours is still to be seen).
- **A webcam another program streams:** with HW Accel's capture on `video18`, the probe's first
  claiming call (setting the format) failed with EBUSY, and HW Accel's snapshot went on answering
  200 in 11 to 25 ms. So we can never break another program's stream by trying.
- **HW Accel's snapshot** `/webcam2/snapshot.jpg` through the U1's nginx on loopback: 200, about
  305 KB, 12 to 25 ms, no login needed from loopback.
- **HW Accel's snapshot answers the first ask late (measured on prints, 2026-12-14; fixed in
  0.7.2).** On parked prints with 0.7.1 every webcam picture showed the head over the print,
  while the macro's count, the head's live position from Moonraker and the plugin's log all put
  the picture 0.35 to 0.6 s after the count and 1.2 to 1.4 s before the head left the spot. A
  probe asking the same address right after the plugin got the park every time (six of six), and
  the plugin's own picture, the first ask after about ten quiet seconds, never did: that first
  answer is about two seconds old. Not a viewer's load (the same with Fluidd open or closed), not
  opening the webcam first (the same with the address chosen on the page). 0.7.2 asks every
  snapshot twice and keeps the second. The cause inside HW Accel is for Lucio; its code as read
  in its repo hands out the next frame. Without HW Accel the plugin opens the webcam itself and
  keeps the first frame after starting it, which cannot be stale. Both confirmed on The
  Engineer the same day: a whole parked print opening the C920 cold at every shot, and a parked
  print with 0.7.2 through HW Accel's snapshot, every picture parked in both.
- **crowsnest on the Pi:** `ustreamer.bin --host 127.0.0.1 -p 8080 -d /dev/video0 -r 640x480`.
  Its picture is the stream's size. *Measured 2026-12-15 (plugin 0.7.3 standalone, the C270):*
  the plugin finds it by its command line (a plain `pgrep ustreamer` does not: ustreamer renames
  its process) and asks `http://127.0.0.1:8080/snapshot`; test shots kept. The same picture
  reaches the network only through Mainsail's web server (`/webcam/?action=snapshot`), which The
  Engineer used as its own snapshot address, test shots kept.
- **Found on the way (Camera HW Accel 0.1.11, reported to Lucio):** its udev rule runs
  `/userdata/bespok3d/etc/init.d/s65camera-usb`, but the manifest links the script into
  `.../init.d/autostart/`, so plugging a webcam in, or out, while the printer runs does nothing;
  at boot the autostart folder starts it with `/dev/video18`. Started by hand, it streamed at once.

**The shape (his calls):**

- **In the plugin, not a companion**: standard library only and light, so one package installs
  everywhere, the standalone install included. If it grows, it is extracted then.
- **Each shot decides the way:** a snapshot address chosen on the page is always used, and the
  webcam is not opened (a camera on the network, or whatever streams the webcam); otherwise the
  webcam is read directly in a process of its own (`webcam_frame.py`, run once per shot, ended
  after 10 s, so a driver that hangs costs that process only); on EBUSY the program holding it is
  found under `/proc` (read only) and, when it is HW Accel or ustreamer, its snapshot is used;
  any other program is named and the shot is missed (`webcam-busy`) until an address is chosen.
  Nothing here ever stops, restarts or reconfigures another program. Since 0.7.3 the program
  found is remembered with its pid, and while that pid still has the node open (its `fd/`, read
  only) the next shot asks its snapshot at once, skipping the process that opens the webcam only
  to hear EBUSY (about 0.36 s a shot, recorded on a U1 2026-12-14; not measured again);
  once it lets go, the next shot opens the webcam as before. An `rtsp://` or `rtsps://` address
  is refused by the settings check with a hint (go2rtc), not only for its start.
- **It is an output like the others**, `webcam`, fired on its own thread beside a box and the
  camera on USB, counted per output in the shot record, and, with neither found, shown as "the
  box" (board `webcam`) so the test shot and the header work as they do for the companion.
- **Off until ticked** (`outputs_on`, as the servo): it writes to the printer's disk.
- **The pictures stay on the printer:** `var/lib/layer-intervalometer/webcam/<folder>/00001.jpg`,
  a folder per print (its start in the printer's time, then its file's name), `test-shots`, and
  `timer-<day>`. Never written below 200 MB of free disk (`disk-full`). The page lists the
  folders, gives each as a zip written as it is sent (stored, JPEGs do not shrink), and deletes
  one when asked twice, never during a print. Since 0.8.0 the page forgets the first ask after
  5 s, and an ask for one folder or for Clear all forgets any other (his call, 2026-12-15).
- **Make the video** (0.7.3, his call of 2026-12-14, his preferred way over a zip into the tool):
  the page opens the video tool on his site in a new tab (`#from-printer`) and, once the tool
  says it is ready, sends it the folder with `postMessage`: a start (folder, count), each picture
  read from `/webcam/picture` as an `ArrayBuffer` handed over, an end. The tool cannot be served
  from the printer (plain http has no encoder, section 10 of the guide), so the pictures cross
  from the printer's tab to the tool's inside the browser, and the tool's `connect-src 'none'`
  still holds. The printer's page takes the ready only from the tab it opened at the tool's
  origin and sends only to that origin; the tool takes messages only from `window.opener`, in
  order, from one sender, JPEG only (`video-tool/printer_handoff.mjs`, a test on each side holds
  the kinds together). *Passed on a U1 (2026-12-15) in Chrome and Safari*, Download and
  Delete unchanged; how long a 450-picture folder takes is not measured yet.
- **View and the storage line** (0.7.3): View draws a card of the folder's pictures, each tile the
  picture itself from `/webcam/picture`, `loading="lazy"`, so only what is scrolled to is read;
  no small copies are made on the printer (standard library only). The card is drawn on View, not
  on each `/status`, and closes when its folder goes. `/status`'s webcam report carries
  `free_bytes` (the disk left where the pictures are kept, read with `shutil.disk_usage` on the
  nearest folder that exists), shown above the folders with their count and size; **Clear all**
  is `/webcam/delete-all`, asked twice on the page, refused during a print (409), its own exact
  nginx block.
- **Not yet:** a camera that leaves out the Huffman tables (the C920 does not); choosing which of
  several webcams (the lowest node is used); the webcam's own size or controls (the best MJPG up
  to 1080p). (A folder's pictures on the page beyond the latest: View, 0.7.3.)

*To measure:* a print's folder downloaded and made into a video; memory on the printer while it
shoots. (Measured since: the C920 through HW Accel and read directly, 2026-12-14; the Ender 2 Pro
through crowsnest, 2026-12-15.)

### 4.12 A camera's console: UniFi Protect and Home Assistant (plugin 0.8.0, his calls of 2026-12-14 to 17; step 0 measured)

**Why:** a camera already on the network, behind a console that decodes it, costs the printer one
HTTP request a picture and no video decoding (ffmpeg is too heavy for printers with 256 to 512 MB;
section 4.11). UniFi Protect's own API first; Home Assistant's camera entities after their own
step 0 (2026-12-17, below), which brings any camera Home Assistant shows.

**Step 0, measured 2026-12-15** (`probe.py` on his Mac, a clock on the screen in front of the
camera, the same clock for the request's send time; results kept privately, they show his rooms):

- **G3 Instant, normal snapshot:** 41 of 41 answered, 640 x 360. Picture age 0.04 to 0.56 s,
  median 0.3 s, after 10 s or 60 s of quiet as much as every 2 s. A second ask right after the
  first brought the same frame or one as old. 87 to 424 ms a request from the Mac, one 1.1 s
  (that ask waited for a new frame: its picture was newer than the ask).
- **G3 Instant, `highQuality=true`:** 41 of 41 refused, HTTP 400, `{"error":"Camera does not
  support full HD snapshot","name":"BAD_REQUEST"}` (Protect 7.4.114; the parameter is the one
  Ubiquiti's spec 7.2.105 names).
- **G4 Bullet (wired), both:** 82 of 82 answered, 2688 x 1512 with or without `highQuality`
  (about 400 KB). The clock in every picture reads x.18 or x.68: **the console renders a picture
  every 0.5 s on a fixed beat and hands out the last one.** Age 0.18 to 0.69 s (median 0.45 s);
  quiet spells change nothing; a second ask gives the same frame or one as old. From a U1:
  165 to 376 ms a request, median 186 ms (from the Mac, median 276 ms).
- **Third-party cameras adopted into Protect (2026-12-16, three of his):** all refused full HD with
  the same 400. The normal snapshot: two answered (128 KB and 340 KB, so larger than the G3's);
  one answered 500 `{"error":"Unexpected error","name":"UNKNOWN_ERROR"}`: the console had no
  picture of it.

**The shape (his calls):**

- **One ask a shot, no ask-twice:** a picture is at most about 0.7 s old, under the park's wait
  (section 4.10), so a parked picture is parked. Unlike HW Accel's snapshot (4.11), nothing is
  stale after a quiet spell.
- **High quality first, the small snapshot after a refusal** (his call): the 400 is told apart by
  its words ("does not support full HD"), answered with the normal snapshot, and remembered for
  that camera until the service restarts; `/status` says `small_only` and the Webcam row says why,
  with the last picture's size (`last_size`, read from its JPEG frame header: no fixed size is
  claimed, the third-party cameras' normal snapshots are larger than the G3's). Any other refusal
  is the shot's reason (`protect-key-refused` for 401 and 403, `protect-http-<code>`; a 500 is
  worded as the console having no picture of the camera).
- **Settings with the outputs, the key apart** (his pick B of the two mocks,
  `li-0.7.4-patch/protect-source-mock.html`): `network_camera_kind` ("protect"),
  `network_camera_address`, `network_camera_id` and `network_camera_own_certificate` are saved
  with Save the outputs. The key is posted on its own (`/webcam/protect/key`, `key-clear`) and
  kept in `var/lib/layer-intervalometer/network-camera-key`, mode 0600, written whole and renamed
  into place; never in the settings, `/status`, the log or an answer. The camera list is
  `/webcam/protect/cameras`, a POST of the address as typed, asked with the saved key. All three
  under `/webcam/`, each with its own exact nginx block.
- **The console's own certificate** is accepted while the tick is on (the default): consoles come
  with a certificate no library trusts, as Home Assistant's integration also allows.
- **Standard library only:** `urllib` with an `HTTPSHandler` of its own context, never a proxy.

**Home Assistant, step 0 measured 2026-12-17** (`probe.py`, the same clock; his Home Assistant OS
18.4, Core 2026.11.2, which answers on **port 80**, 8123 closed, as new installs do since 2026.8;
a user made for the printers, not an administrator, with a long-lived token):

- **The G3 Instant through Home Assistant's UniFi Protect integration** (`camera_proxy` of the
  high, medium and low channel entities): 41 of 41 each, **640 x 360 on every channel**, ages 0.04
  to 0.51 s where the clock was readable, on the same 0.5 s beat as Protect direct; 85 to 492 ms
  a request, median about 135 ms; "Preload stream" on or off changes nothing. Home Assistant
  hands on Protect's own snapshot; it decodes nothing for this camera.
- **A Tapo C100 through Generic Camera** (RTSP `stream1` and `stream2`, no still image URL:
  Tapo cameras have none; the official TP-Link integration refused the camera, and the
  community one also takes its picture from the stream): 41 of 41 each, HD 1920 x 1080, SD
  1280 x 720. **The picture is of a moment 2.03 to 2.21 s after the ask**, and arrives 2.35 to
  2.67 s after it, after quiet spells, back to back and every 2 s alike: Home Assistant opens
  the stream for each ask and keeps its first whole picture. Never stale, but slow. Generic Camera
  offers no "Preload stream" here, so there is no warm path.

**The shape for Home Assistant (his calls of 2026-12-17):**

- **Laid out as Protect's:** `network_camera_kind` "home_assistant", the same address, id, tick
  and camera list fields (`page_console_view.py` serves both kinds, `CONSOLE_KINDS` holding what
  differs). The address is taken whole, no port assumed. The id is the camera entity
  (`camera.<area>_<name>`, up to 255 characters). The list is `/api/states`, the entities whose
  id starts `camera.`, named by their `friendly_name`.
- **The token apart, as the key:** posted to `/webcam/home-assistant/key` and `key-clear`, kept
  in `home-assistant-token` beside the key's file (the same argument, no new one), sent as
  `Authorization: Bearer`. Refusals: `home-assistant-token-refused` (401, 403),
  `home-assistant-http-<code>` (404 worded as no such camera), and, for Protect alike
  (`<service>-...`, `network_camera.unreachable_reason`): `-certificate`, `-not-https` (an https
  address on a server speaking plain http, his first try on 2026-12-17: OpenSSL's "wrong version
  number") and `-unreachable`, so the page names the service instead of "the snapshot address".
- **One ask a shot.** A picture through Home Assistant is never older than Protect's, and a
  stream camera's is newer than the ask.
- **The park's wait (his pick 1 of three, 2026-12-17):** every picture's time to come back is
  kept (`last_answer_s` in `/status`, any source), and with parked pictures on, the Webcam row
  warns when it is longer than the park's wait, naming a wait half a second above it, rounded up
  to the half second. Not chosen: raising the wait by itself (the user loses the say), or
  holding the head until the picture comes (a change to the park package).

*Not yet:* RTSP and ONVIF straight from the printer (the 2.1 s is the camera's to give a whole
picture; the printer would wait as long and decode H.264 besides, section 4.11).

### 4.13 Moonraker's clients (plugin 0.10.0, his call of 2027-01-01; not yet run on a printer)

So that Fluidd and Mainsail can have a card, on the model of Print Scheduler's `scheduled_prints`.

- **The component** (`plugin/files/moonraker/layer_intervalometer.py`) runs inside Moonraker, on its
  event loop. It passes requests to the service and decides nothing. Its endpoints are in
  `plugin/doc/README.md`, "For other interfaces".
- **The summary** (`client_summary.py`) and not `/status`: that one is the page's own and names
  serial devices. The summary's names are for others to build on, so they are kept. It has no
  address, no key and no serial number. The print's layer is left out: a client has it already, and
  it would make every layer a change.
- **Only what a card needs can be changed:** a test shot, `take_pictures`, the timer. A shot that
  was not taken is an answer with its `outcome`, not an error.
- **Changes** (`change_announcer.py`): a thread compares the summary once a second and has the
  component send `notify_layer_intervalometer_changed`, which carries nothing, so a stranger calling
  it can only make clients read again. The parts that fire know nothing of it. Without the
  component it asks once a minute.
- **The camera slider** (an idea of 2026-12-02, planned 2027-01-01) does not go through this: the
  service will drive it itself, since a move has to wait for the shot before it.
- **Before the release:** the standalone install has to place the component too, as Print
  Scheduler's does (section 4.9: the two installs walk together).

## 5. The line protocol (proposal)

Plain text, one line per message, newline ended, ASCII only. The printer always speaks first. The
box answers every line with exactly one line. Baud rate is irrelevant on USB.

| Printer sends | Box answers | Meaning |
| --- | --- | --- |
| `hello` | `box layer-intervalometer <firmware version> board=<name> outputs=<list>` | Identify. `outputs` is a comma list out of `cable`, `servo`, `bluetooth`, `infrared`. **Since box firmware 0.5.0** each infrared code is an output of its own, `infrared:nikon`, `infrared:canon`, `infrared:pentax` and `infrared:sony`, so the line is still five words and plugin 0.0.19 and older still find the box |
| `configure <key>=<value> ...` | `configured` or `refused <reason>` | Set timings and which outputs fire. Kept in memory only |
| `fire <number>` | `fired <number> <output>=<ok or reason> ...` | Fire every output once, in the board's order. The number comes back so a late answer cannot be mistaken for a newer shot |
| `fire <number> <output>,<output>,...` | the same, for the outputs named, in their order | **Since box firmware 0.5.0** (his call, 2026-12-02). Fire exactly these, in this order; an output the board lacks answers `not-on-this-board`, a name given twice fires once. Two infrared releases in one shot are 100 ms apart (a proposal). A list that is not well formed (a name not starting with a lower-case letter, an empty name) makes the line no `fire`: answered `unknown`, nothing fired |
| `status` | `status bluetooth=<silent, advertising, connected, encrypted, starting or not-started> paired=<yes or no> name=<the name a phone lists>` | For the page, asked every 5 s while a box is found. The name goes last, as the rest of the line, because it has a space. **Built in box firmware 0.4.0** (the planned button count was dropped). `not-started` **since 0.5.1**: the radio would not start and the box goes on without it, its phone output answering `radio-not-started`. `starting` **since 0.5.2**: the radio is tried a few seconds after the start, the phone output answering `radio-starting` meanwhile |
| `forget` | the same as `status`, after the forgetting | Drop every paired phone and the one connected now. **Built in box firmware 0.4.0**, for the page's "Forget paired phones" |
| `faults` | `faults count=<n>`, then when there was one `name=<exception name>` (absent for a fault with no exception), `at=<ms after the box started>` and, as the rest of the line, `where=<place>` | **Since box firmware 0.6.1** (written 2026-12-05; his call of 2026-11-30). The faults the box got past since it started and the last one, kept in memory; fires nothing. Takes the place of `faults.txt`. The plugin (0.0.27, `box_faults.py`) asks every 30 s, shows it on the box card, and on each rise in the count asks `fault-trace` and keeps the fault in its history (`fault_history.py`); a box that answers `unknown` shows nothing. **Since USB camera companion 0.4.0** (written 2026-12-11) the companion answers it too, `at` being ms since the companion started; a crash of its camera process has no name and its place is `the camera process ended, exit code <n>, <signal>`. Plugin 0.6.0 asks it on the same schedule into the same history |
| `camera` | `camera present=yes model=<model>`, the model as the rest of the line, or `camera present=no` | **The USB camera companion only, since 0.3.0** (written 2026-12-10, his call). Whether its camera process has a camera open, and which; fires nothing and answers at once from a block of memory the camera process writes, so a shot in progress never holds it up. The camera process checks the camera is still on its USB port every 5 s between shots (gphoto2's detection, which never talks to the camera), so one switched off, asleep or unplugged reads as none within seconds. The plugin (0.5.0, `companion_camera.py`) asks every 5 s and names the camera on the box card; a box, or an older companion, answers `unknown` and the card says only a test shot can tell |
| `card` | `card yes`, `card no`, or `card unknown` with no camera open | **The USB camera companion only, since 0.4.1** (written 2026-12-11, his call). Whether the open camera keeps its pictures on a card. `no` once a new file arrives in the camera's own memory, a path with no folder such as `//capt0000.cr2` (a 1000D with no card, on a U1, 2026-12-11: the shot is answered and the picture is lost); `yes` again once one arrives in a card's folder. Fires nothing. Kept apart from `camera` so an older plugin's reading of that line does not change. Plugin 0.6.1 asks it after each `camera present=yes` and warns on the Camera on USB row; an older companion answers `unknown`, and nothing is said |
| `sends-pictures` | `sends-pictures yes`, `sends-pictures chdk-no-pictures`, or `sends-pictures unknown` with no camera open | **The USB camera companion only, since 0.4.2** (written 2026-12-14). Whether the open camera sends pictures to the page. `chdk-no-pictures` for a camera on libgphoto2's CHDK driver, whose files cannot be read after the first (section 4.8). Fires nothing. Kept apart from `camera` for the same reason as `card`. Plugin 0.6.4 asks it after each `camera present=yes` and puts the CHDK line in place of the small picture; an older companion answers `unknown`, and the page is as before |
| `picture` | `picture saved`, or `picture <reason>`: `no-camera`, `no-picture`, `raw-only`, `busy`, `slow`, `not-kept`, `error-<reason>` | **The USB camera companion only, since 0.3.0** (written 2026-12-10, his call; the tester's ask of 2026-12-08). Reads the latest shot's whole JPEG off the card into `/tmp/layer-intervalometer-usb-pictures/picture.jpg`, up to 25 s; refused while a shot runs. Each new file's thumbnail is kept there unasked, read after the shot is answered. The plugin (0.5.0) asks it only between prints, serves both pictures behind the same authentication as `/status`, and shows them on a "Latest picture" card while the companion is found (since plugin 0.6.0: the small one in the print card, the whole one in a card of its own). **Measured on a U1, 2026-12-10 (his timing, rough):** a whole 1000D JPEG, RAW and JPEG saved, was kept in a few seconds, under 7 s; the companion's log has the JPEG on the card at 21:14:22.9 and kept at 21:14:29.2, the click falling between. A 1000D on RAW alone answers `raw-only`, and the page says so. Not yet measured: a D7000 JPEG, and whether every camera gives a JPEG thumbnail (one that does not is skipped) |
| `fault-trace` | `trace count=<n> <traceback>`, the traceback on one line (each backslash doubled, each line ending a backslash and an `n`), or `trace count=<n>` when the last fault has none | **Since box firmware 0.6.1** (his call, 2026-12-05: keep the traces). The last fault's traceback, at most 1200 characters (its end), kept in memory; the count says which fault it belongs to. **Since USB camera companion 0.4.0** the companion answers it the same way, with up to 4000 characters of a Python traceback, its end |
| `exit-to-prompt` | `exiting` | **Since box firmware 0.4.2.** Ends the box's program and switches Ctrl-C back on, so mpremote can take the board. Never sent by the printer; a person sends it before copying files |
| anything else | `unknown` | |
| any request whose answer raised on the box | `error <name of the error>` | **Since box firmware 0.4.1.** Still exactly one line back. Inside a `fired` line an output that raised is `<output>=error-<name>`, and the other outputs still fire |

Rules:

- Settings live on the printer. **Decided 2026-12-02 (his call): the choice of outputs travels
  with every `fire`**, as the list above, instead of a `configure` the box keeps: the box holds no
  choice, so a box replugged or restarted can never fire with a stale one, and there is nothing to
  keep in step. Keeping a choice in memory stays an option for the standalone board, when it is
  made, which has no printer to ask.
- The box's own button fires every output it has, every infrared code included: it is the test of
  the board (his call, 2026-12-02). The page's test shot is the test of the setup: it carries the
  choice.
- The service waits a bounded time for `fired` (the longest configured pulse plus a margin). No
  answer is a missed shot with the reason "no answer", and the next shot starts with `hello`
  again.
- The protocol has a version through the firmware version in `hello`. The service refuses a box
  whose major version it does not know, and says which firmware it wants.

As written on 2026-11-17, the box's side (`firmware/box/line_protocol.py`) knew `hello` and
`fire`. **Since box firmware 0.4.0 (written 2026-11-29; on the bench XIAO the same night, measured: `hello` said 0.4.0, `status` said `encrypted paired=yes` with a phone on, `advertising paired=yes` once it left, and after `forget` `advertising paired=no`; the phone then offered to pair again, which he declined, and he forgot the box on the phone by hand)** it also answers
`status` and `forget`; `configure` is still answered `unknown`. Neither new request can fire
anything: the only path to a shot is still a well-formed `fire`. The service (`box_radio.py`,
plugin 0.0.13) shows no radio for a box that answers `unknown`, and refuses to forget on it.
What the box cannot know is not shown: today's boards cannot tell whether the cable is plugged in
or an infrared light is fitted, only that the board has the output. A carrier board could add a
jack switch contact (plug in), a sense line on the camera's remote lines (many cameras hold them
up while on: to be measured), and the light's current or a receiver beside it.

## 6. The box firmware

One MicroPython program for both boards, with a pin table per board. The shield's map is in
`hardware/trigger-shield-pin-map.md`. **Since box firmware 0.2.0** the table is
`firmware/box/board_table.py`, and the box reads which row is its own from a one-line board file
(section 10, made on 2026-11-28); the cable output drives GPIO 3 and 4 on a XIAO C3 on the
shield, with GPIO 3, 4 and 10 driven low first thing. On the board since 2026-11-28: `fire` and
the shield's button fire the D7000 (check 5). **The whole chain on his U1 (measured,
2026-11-28 evening):** plugin 0.0.9 as a `.b3`, the box on the U1's hub, found as
`board xiao-c3-shield; firmware 0.2.0; outputs: bluetooth, cable` on its
`usb-Espressif_USB_JTAG_serial_debug_unit_...-if00` port. A 1 min 53 s cube by time every 10 s:
13 shots asked, 13 sent, the D7000 took 13 pictures, ended `complete`. The same cube per layer:
8 asked, 8 sent, 8 pictures, `complete`. The first timelapses through the cable.
**Box firmware 0.3.0 (written 2026-11-29; passed on the bench and on his U1 the same day):** a new board name,
`xiao-c3-carrier`, for our own carrier board: the shield's GPIO numbers for the cable (3, 4), the
button (7) and the servo (10), plus the infrared light on GPIO 5, all driven low first thing;
GPIO 6 (D4) stays free for the status light (since 0.6.0 its ring's data line, held low first thing too). The breadboard bench of 2026-11-28 runs as it until
the carrier is on perfboard (his call, 2026-11-29). `fire` and the button fire the phone, then
the cable, then the light, which sends Nikon's release once (`infrared_release.py`, the burst
the bench sent) and waits for it to finish, answering `infrared=ok` or `infrared=still-sending`.
The plugin needs no change for it: a box of major 0 may list any output, and the page shows an
`ok` as "sent". **Measured 2026-11-29 (his report):** on the bench XIAO `hello` answered
`box layer-intervalometer 0.3.0 board=xiao-c3-carrier outputs=bluetooth,cable,infrared` and
`fire 1` answered `fired 1 bluetooth=ok cable=ok infrared=ok`. On his U1 with plugin 0.0.9 the
box was found with the three outputs, the page's test shot fired the D7000 through infrared,
and a 1 min 53 s cube per layer gave "8 shots asked, 8 sent", ended `complete`, the D7000 on its
remote release mode with the light aimed at a receiver. **The first timelapse through infrared.**
By time was not run; it uses the same output. The free-running timer was (his report, the
same day, 12:48): 8 pictures asked, 8 sent, stopped from the page, 8 pictures on the D7000.
**Box firmware 0.5.0 and plugin 0.0.20 (written 2026-12-02, his calls the same day; not yet on a
board):** Canon's infrared release beside Nikon's (`infrared_release.py`: two bursts of 16 cycles of
32768 Hz whose starts are 7.82 ms apart, "release now"; read from hobbyists' reverse-engineering of
the RC-1, not yet tried on a camera; his Rebel XS has no infrared receiver, by Canon's support
page). Pentax's and Sony's were added the same afternoon (his call), from captures made apart and
compared only as facts, never copied from another project's code (his call: a library of these codes
is under a non-commercial licence): Pentax 38 kHz, 13 ms on, 3 ms off, seven 1 ms pulses 1 ms apart;
Sony 40 kHz, Sony's remote protocol with the shutter's 20 bits `B4B8F`, three frames 45 ms apart,
sent as three writes so each fits the 48 symbols of a C3 RMT channel (Espressif's figure, not
checked on the board). Neither tried on a camera. Each code is an output of its own in `hello`, and
`fire` may name the outputs and their order (section 5). The light's RMT channel is made on Nikon's
carrier at start and remade only when a release needs another carrier, so a Nikon-only box runs as
measured; remaking it on the C3 is read from MicroPython's documentation, to be measured on the
carrier board (Canon then Nikon, the receiver on the bench reading both). The button fires
everything. The plugin's box card has a switch per kind of output and the infrared codes as rows,
ticked to send and ordered by dragging or by typing a place (his ask); the settings `outputs_off`
and `infrared_codes` (default: nothing off, every code: Nikon, Canon, Pentax, Sony) make the list on
each `fire` to a box on 0.5.0 or later (`output_choice.py`). An older box, and the USB camera
companion, get `fire <n>` alone and fire everything, and the card says so.

**The four codes on the bench (measured, 2026-12-02 evening, his output;
`firmware/bench/infrared_codes_check.py` on the bench XIAO with 0.5.0's files, the TSOP38238 on
GPIO 20):** Nikon, Canon, Pentax, Sony and Nikon again, sent through `InfraredLight`, the channel
remade for each carrier. Every part heard: Nikon 15 of 15 (its 63 ms gap, sent as two halves,
heard as one 63160 us quiet; every other part within about 70 us: 2017 for 2000, 27930 for
28000), Canon 3 of 3 within 77 us (heard well although 32.8 kHz is off the receiver's 38 kHz),
Pentax 15 of 15 within 99 us, Sony's three frames 41 of 41 each within 52 to 98 us, and the last
Nikon as the first. **Remaking the channel for another carrier works on the C3, and so do Sony's
frames as separate writes.** The codes are still untried on a Canon, Pentax or Sony camera.
Then the box program by hand on the same board (his output): `hello` answered `box
layer-intervalometer 0.5.0 board=xiao-c3-carrier outputs=bluetooth,cable,infrared:nikon,
infrared:canon,infrared:pentax,infrared:sony`; `fire 1 infrared:canon,infrared:pentax,
infrared:sony,infrared:nikon` answered `ok` for each and **the D7000 fired**; `fire 2
infrared:canon` answered `ok` and the D7000 did not fire. The other makers' codes before Nikon's
do not upset a Nikon, and the light is on Nikon's carrier again after three others.

**Box firmware 0.5.1 and 0.5.2, plugin 0.0.24 and 0.0.25 (written 2026-12-02 night, his go the
same evening):** on his U1 that evening the bench XIAO (the carrier circuit, unchanged) stopped
about 1.1 s after each power-up, written to `faults.txt`: switching the radio on (`active(True)`
in `bluetooth_remote.py`) raised `OSError` EIO and the program ended, cable and infrared light with
it, so the printer found no box. 0.5.1 made a radio that will not start cost Bluetooth alone
(`status` answers `bluetooth=not-started`, the phone's output `radio-not-started`). **Then measured
the same night:** the failure was not the U1. Every start within the first seconds after the chip
started failed (tries from 1.2 s to 2.6 s): power-ups on three U1 ports and cables, on a charger
and on the Mac, with the pairing keys file set aside, and after `machine.reset()` with the power
on. From the prompt minutes later the radio came on every time: the radio alone, after the pins,
the cable's lines, the light's RMT channel and the name, with the box's own radio code, and with
the whole program imported first, each with the same free memory, about 108 KB, largest block
64 KB (`firmware/bench/radio_start_check.py`); and the whole program started by hand from the
prompt came up with its radio on. So it is the moment after the chip starts, not the code, the
power, the memory as measured from the prompt, or the keys. **And it came with 0.5.0:** box
0.4.2's files on the same board, after `machine.reset()`, started the radio (measured the same
night). The two start the same way; 0.5.0 loads more code before its radio. The leading
explanation, not measured: MicroPython's memory grows into the chip's while that code loads at
power-up, leaving the radio's controller too little at that moment, so 0.5.2 writes the free
memory with each failed try (`board_memory.py`). **0.5.2:** the box answers the printer from its first moment
and tries the radio from its loop 5 s, 10 s and 30 s after the program starts (a proposal; nothing
between 2.6 s and minutes has been tried), each failure in the fault log; meanwhile `status`
answers `bluetooth=starting` and the phone's output `radio-starting` (`radio_start.py`). **On the
bench XIAO after `machine.reset()` (measured the same night): the first try, at 5 s, started the
radio**, nothing written to the fault log. Why 0.5.x cannot start it in the first seconds is still
open; a failed try now writes the free memory down, and none has failed since.

| Function | GPIO | Notes |
| --- | --- | --- |
| Shutter | 3 | High fires **(measured)** |
| Focus | 4 | High is on; "likely focus" until a plug confirms the jack |
| Servo signal | 10 | Through an optocoupler; whether it is inverted is not measured yet |
| Button | 7 | Low when pressed, pull-up on the shield **(measured)**; the chip's own pull-up on the carrier |
| Infrared light | 5 | Carrier board only, since box firmware 0.3.0: the light's transistor, high to light **(measured on the bench, 2026-11-28)** |
| RS-485 | 1, 2 | Never touched |
| Light on the Core | 8 | The Core's own RGB light **(read: CyberBrick's pinout diagram)**; not present on a XIAO |
| Light on the shield | not known yet | One of the six unmapped holes |

What it does:

- **First thing at boot, drive GPIO 3, 4 and 10 low.** The transistor bases have no pull-down
  **(measured)**, so a floating pin could fire a camera at power-up.
- **Cable shot:** focus line on, wait the focus lead, shutter line on, wait the hold, both off.
  On the D7000, check 11 of section 8 settled the order on 2026-11-27: the shutter line is only
  powered while the camera is awake, so from sleep it does nothing alone, and focus closed first
  or at the same moment releases **(measured)**. Focus first is right, and on manual focus the
  lead can be short: both at once was enough there. The focus lead is also what wakes a camera
  that has gone to sleep. On the D7000 the only sleep found in the manual is the exposure meters switching off,
  after 6 s by default, and a half-press brings them back **(read: Nikon's manual, pages 39 and
  296)**. The cable's focus line does count as that half-press **(measured: check 11)**; check 12
  tests it after hours of idling. If testing shows shots lost to sleep anyway, a short focus-only pulse
  every few minutes is the remedy, and it is only possible on the cable. The camera has to be on
  manual focus: with autofocus on, it refuses a release it cannot focus for **(read: pages 296
  and 300)**, and the box gets no sign of it.
- **Servo shot:** 50 Hz pulses from rest angle to press angle and back.
- **Bluetooth shot (XIAO only):** the box appears to the phone as a paired shutter remote. The
  stock Core cannot do this from our code, because Bambu removed the `bluetooth` module
  **(measured)**. On an ESP32-S3 running MicroPython it works with an Android phone and an
  iPhone, bond included **(measured: check 14 of section 8)**: a HID device with one report of
  one byte, volume up on bit 0, which most camera apps take as the shutter.
- **Infrared shot (our own carrier board):** an infrared light sends the same short burst a
  camera maker's own wireless remote sends. Nikon and Canon bodies with a remote sensor take it,
  and so do several others. It needs no cable and no pairing. Nikon's remote has a single command, release, so there
  is no harmless infrared signal to keep a Nikon awake with. It also has limits that the page
  must state: the light has to see the camera's sensor, the camera has to be in its remote
  release mode (which some bodies leave by themselves after a while), there is no separate focus
  step, and the box gets no sign that the camera fired. Which maker's burst to send is a setting.
  On the D7000, read on 2026-11-17 and not measured (`hardware/nikon-d7000.md` has the pages and
  the burst's timing): the camera leaves remote mode after a wait set by its Custom Setting c5,
  1 minute by default; the longest choice is reported as 15 minutes, on another model; whether
  each shot restarts the wait is not in the manual; and once the wait has run out, only a
  half-press of the camera's own shutter button brings remote mode back. So a layer longer than
  the wait loses the camera for the rest of the print. The body has two receivers, one on the
  front and one on the back, so the light can sit behind the camera. And in remote mode the
  camera's own shutter button does not release, and neither does the cable, so infrared and the
  cable exclude each other on this body **(measured: check 8 of section 8, 2026-11-27)**.
- **It reads lines from the USB console and answers them. Since 0.4.2 (his call, 2026-12-01)
  Ctrl-C stops it only in its first 5 s; after that the `exit-to-prompt` line ends it** and
  switches Ctrl-C back on (`ctrl_c.py`, `micropython.kbd_intr`), so one stray 0x03 byte from a
  printer cannot leave the box at its prompt. The 5 s after power-up are the way in if the program
  is ever broken: unplug, plug back in, mpremote at once. Before that, from 2026-11-30, Ctrl-C
  stayed on (his call that day), and the 2026-11-17 plan to switch it off with a button way in
  was dropped (below). Every other fault is answered or waited out (below). **Whether `kbd_intr`
  takes effect on the C3's USB console was read off the board: it does** (measured on the bench
  XIAO, 2026-12-01, below).
- **The program stopped at its prompt on his U1 (measured, 2026-11-30; plugin log):** box 0.4.0 on
  the bench XIAO was found at 20:42 after the plugin's install, answered the plugin's `status`
  every 5 s and `hello` every 30 s through an idle night with no print and no phone, and at 02:40
  answered `hello` from its MicroPython prompt (the echo, then a traceback). Unplugging it and
  plugging it back brought it back. The traceback that stopped the program was not kept: the
  plugin clears the line before each question. **Cause not yet seen**; the candidates are an
  error escaping the loop (any Exception ended the program until 0.4.1) and a stray Ctrl-C byte
  on the line. A soak on the Mac that keeps every byte (`notes/box_soak.py`, not committed) is
  running to catch it, first at a hundred times the plugin's rate, to tell a count of questions
  from a length of time.
- **Box firmware 0.4.1 (written 2026-11-30, not yet on a board): a fault never ends the program.**
  An output that raises answers `error-<name>` and the next output still fires
  (`box_outputs.py`, `output_failure.py`); a request whose answer raised is answered
  `error <name>`; a round of the loop that raised (the console, the button) is waited out for
  0.5 s and the loop goes on. KeyboardInterrupt is not an Exception, so Ctrl-C still stops it, for
  mpremote. A fault in a round is not reported anywhere: there is no line to answer it on.
  **Every fault is also written to `faults.txt` on the box's flash** (`fault_log.py`): when (ms
  after start), where (firing an output, answering a line, a round of the loop, or ending the
  program, which `main.py` catches while the program starts), and the traceback. At most 10 per
  start, started afresh past 4 KB, written only on a fault, to spare the flash. Read with
  `mpremote connect PORT cat :faults.txt`. **His call (2026-11-30): this file is for the hunt;
  before the release it gives way to a `faults` request that tells the printer** (a count and
  the last error's name, answered `unknown` by older boxes), so a released box does not write
  its flash for this. **Done in box firmware 0.6.1 (written 2026-12-05, not yet on a board):**
  `fault_log.py` counts in memory and keeps the last fault's name, place and time; `faults`
  answers it (section 5); nothing is written to the flash, and tracebacks are no longer kept. A
  fault that ends the program at its start shows as the traceback at the prompt, which plugin
  0.0.16 reads as `box-at-prompt`. **His call (2026-12-05): keep the traces**: the last fault's
  traceback is kept in memory too (at most 1200 characters, its end) and answered to
  `fault-trace`. Plugin 0.0.27 shows the count on the box card, and on each rise asks for the
  trace and keeps the fault in a history of the last 20 (`box-faults.json`, read by the page's
  "Box faults" card and `/box/faults`; `/box/faults/ask` asks at once). Since plugin 0.6.0 the
  USB camera companion's faults go into the same history, the card is "Faults", and a fault is
  kept once even when another came in between (the history compares every kept fault).
  **Plugin 0.0.16** writes to its log whatever a box said unasked before clearing the line
  (`serial_line.py`), which is where 0.4.0's last words went on 2026-11-30. It also tells a box at its prompt apart (`box-at-prompt`: a traceback or `>>>` among
  the lines that answered `hello`) and says to unplug and plug the box back in.
- **The cause, found 2026-12-01 (measured: the bench XIAO's `faults.txt`, box 0.4.1):** 13
  faults over two starts, every one `UnicodeError` at `box_main.py` line 98,
  `sys.stdin.read(1)`: a byte arrived that is not valid UTF-8, and reading the console as text
  raised. 0.4.0 caught nothing there, so the program ended: the night of 2026-11-29 fits. The
  last start, ten faults between 35 s and 54 s after power-up, was on a U1 with the plugin
  installed (S23 shots). The Mac soak (24 h 50 min, 0.4.1, `notes/box-soak-20261130-093727.log`)
  caught none, so the bytes come from the printer's side. Who sends them is not known: the stock
  `60-usb-serial.rules` on both U1s only sets mode 0666, and the plugin sends only ASCII.
- **Box firmware 0.4.2 (written 2026-12-01, on the bench XIAO the same day): the console is read as bytes**
  (`console_reader.py`, `sys.stdin.buffer`, present on the bench XIAO: `<io.FileIO 0>`), so a
  byte that is no text cannot raise. Such a byte drops the line it landed in, up to its ending,
  and opens a burst: every byte until 200 ms of quiet is kept (the first 48, the rest counted)
  and written once to `faults.txt` in hex, under the same 10 per start
  (`unexpected_bytes.py`). The hex is to name the sender, and to show whether it ever sends
  0x03. A `fire` landing in a burst is lost and the printer records the shot as missed with no
  answer, as before.
  **On the bench XIAO (measured 2026-12-01):** after the 5 s, mpremote could no longer get in
  (`could not enter raw repl`), and each try was recorded as `3 unexpected bytes on the
  console, in hex: 03 0d 01` (mpremote's `\r\x03\r\x01`; its leading `\r` was answered
  `unknown`), so `kbd_intr(-1)` works on the C3's USB console and 0x03 lands in the record.
  Unplugged and plugged back, mpremote got in at once (the grace works). **The exit line did
  not work:** the drop opened by `03` and `01` had no line ending after it and ate
  `exit-to-prompt`. Fixed the same day: the drop also ends once the console is quiet
  (`console_reader.py`, regression test). **Copied again and passed:** `exit-to-prompt` from the
  Mac, then mpremote got in; after a reset and more than 5 s, mpremote was refused again.
- **Why the button way in was not built (read, 2026-11-30):** the button a XIAO C3 on its own, the
  S3 and the C5 read is their BOOT button, on a strapping pin (GPIO 9, 0 and 28), and holding BOOT
  while the board powers up starts the chip's own download mode, not our program. Only the shield
  and the carrier (GPIO 7) could have used it. Moot since Ctrl-C stays on (above).
- **What `ok` means for Bluetooth:** the phone was sent the key over a paired, encrypted link.
  Nothing comes back from the phone to say its camera took the picture, so the shot record can
  say "sent", never "taken". The reasons for not sending are `no-phone` and `not-encrypted`;
  a send the radio refuses is `send-failed`.

Two ways to fire on the stock Core, to be settled by check 3 in section 8:

| Way | How | What you get | Weakness |
| --- | --- | --- | --- |
| Direct pins | Our script replaces Bambu's `boot.py` and drives GPIO 3, 4 and 10 itself | Cable and servo under our timings | No Bluetooth on the Core |
| Button line | Bambu's `boot.py` stays; our `main.py` pulls GPIO 7 low for a moment, as if the button were pressed | Everything Bambu's firmware fires, phone Bluetooth included | Leans on undocumented behaviour; our timings do not apply |

Either way the service and the protocol are the same; only `outputs` in the `hello` answer
differs. Bambu's flashing tool has a "Reset to Factory Defaults, Time-lapse framework" option that
puts the Core back **(read)**.

Where it lives and how it gets onto a box:

- In the repo under `firmware/`, beside `plugin/`, with its own tests for the parts that are plain
  logic (parsing a line, building an answer, the pulse schedule). That plain logic exists since
  2026-11-17: `firmware/box/line_protocol.py` and `firmware/box/cable_shot.py`, tested in
  `firmware/tests/` and run once under MicroPython 1.22 for Linux. The part that reads the
  serial port and drives the pins does not exist yet, and neither file has run on a board.
  The same day the Bluetooth parts that check 14 proved on the S3 moved in beside them, with
  tests: `shutter_remote_advertisement.py`, `shutter_remote_values.py` (the report map among
  them) and `bond_store.py`, and the bench script ran with them on the S3 as before (5 keys, a
  bonded reconnect, a picture per press). The radio code itself is still the bench script's.
- In the first versions you copy it onto the box by hand from the Mac. Whether the plugin should
  later carry it and write it to the box from the settings page is decision 3 in section 10.

## 7. Hardware stages

Bambu's kit and shield are here to speed up testing, and for nothing else: they let the first
shots happen before anything is soldered. The box this plugin is meant for is our own
microcontroller on **our own carrier board**, built from ordinary parts, so that nobody needs a
Bambu product to use it. Stages 1 to 3 are the fast road to a working system; stage 4 is the
hardware the plugin's documentation will describe.

| Stage | Box | What it needs | What it proves |
| --- | --- | --- | --- |
| 1 | Stock kit on USB | The shutter cable for the D7000 | Cable shots per layer, end to end |
| 2 | The same, plus servo | Part C of the mapping sheet; 5 V to the servo header if USB does not feed it | Servo shots |
| 3 | XIAO ESP32-C3 on the shield | The XIAO, two 1x8 headers at 2.0 mm pitch, soldering | Phone Bluetooth; our own firmware on our own board |
| 4 | XIAO ESP32-C3 on our own carrier board | A 2.5 mm jack, two PC817 optocouplers and resistors (on hand), a servo header fed from USB 5 V, a button, an infrared light with its resistor and a transistor; perfboard first, a drawn board later if it earns one | The whole box without any Bambu part, and a build anyone can repeat |

What our own carrier board takes from the shield's measurements, and what it does differently:

- The same functions on the same GPIO numbers where the board allows, so one pin table serves the
  shield and the carrier.
- A resistor to ground on each output pin, so nothing can fire while the chip boots. The shield
  has none **(measured)**.
- The servo's 5 V straight from USB, since the shield appears to feed its servo only from the
  printer's bus.
- No RS-485 part and no bus connectors.

The carrier board's parts list, wiring and photos belong in the plugin's `doc/README.md`, because
for most people building the box is the first step of installing the plugin.

The first perfboard build is drawn in `hardware/carrier-board-xiao-c3.md` (2026-11-29, not built
yet): the circuit, every part on its hole, every wire, the parts list and the meter checks before
power-up. Re-laid on 2026-12-02 for the 4 x 6 cm perfboard he has (14 x 20 holes), the one to
build, with a JST XH socket for his own 12-LED ring as the status light (kept dim, his call).
The status light on GPIO 6 is in box firmware 0.6.0 (written 2026-12-03, his call: the box's state as one dim colour, amber starting, blue ready, green with a phone, red when the radio would not start, and a white flash per shot; the colours are proposals). The bench check the same night found the ring misreading bits of 3.3 V data at 5 V (white right, single colours scrambled); a 1N4001 in its feed, in place of wire 25, is the fix to try before the colours can be judged. Once a build has passed its checks,
what a builder needs moves into the plugin's `doc/README.md` as above.

### Other boards

The firmware keeps everything that differs between boards in one table (pins, which outputs
exist), so a further board is a table entry plus a pass through the same bench checks. A board is
listed as supported only after those checks have run on it, on real hardware.

| Board | Status | What has to be checked first |
| --- | --- | --- |
| Bambu's Core on its shield | Optional test box (was the first, until 2026-11-17) | Checks 2 and 3 of section 8 |
| Seeed XIAO ESP32-C3 | The reference board | Bluetooth pairing in MicroPython |
| ESP32-S3 dev board with an ESP32-S3-N16R8 module (on hand) | **The first box since 2026-11-17**, Bluetooth only; shows up on the Mac as a standard USB serial device **(measured)**; pairs and bonds with an Android phone and an iPhone as a shutter remote on MicroPython 1.29.0, octal SPIRAM build **(measured: check 14, 2026-11-17)** | Its by-id name on a U1 starts `usb-Espressif_Systems_Espressif_Device_` **(measured 2026-11-19)**, recognised since 0.0.5 (section 4.3). Why its USB port vanished once when a phone dropped (check 14) |
| ESP32-C5 dev board with an ESP32-C5-WROOM-1 module and a battery connector (on hand) | Candidate, lowest priority; shows up on the Mac as a standard USB serial device **(measured)** | MicroPython support for the C5 is about a year old **(read)**; whether its Bluetooth works there is not verified. Its extras (5 GHz Wi-Fi, Zigbee, Thread) are nothing this plugin uses |

## 8. Checks before any code is trusted

In order. Each one is small, and each changes the design if it fails.

**1. Does the printer's Python have `termios`?** Read-only. Expected output: a number.

```
ssh U1 '/usr/bin/python3 -c "import termios, select; print(termios.B115200)"'
```

If it fails, the serial port needs a different route and the "no wheels" plan changes.

**2. Does the Core run a `main.py` after Bambu's `boot.py`?** With the Core on the Mac, in `screen`
at the `>>>` prompt:

```
f = open('main.py', 'w'); f.write('print("main.py ran")\n'); f.close()
```

Press the Core's reset button and watch for `main.py ran`. Then remove the file again:

```
import os; os.remove('main.py')
```

**3. Does pulling the button line low fire Bambu's own logic?** Stock firmware, phone paired as
before, Core on the Mac, at the `>>>` prompt:

```
from machine import Pin; import time
```

```
button_line = Pin(7, Pin.OUT, value=0); time.sleep_ms(150); button_line.init(Pin.IN)
```

Expected if it works: the phone takes a picture. Electrically this is the same as pressing the
button: the line has a pull-up and a switch to ground, and nothing else drives it. If the real
button stops responding afterwards, press reset; that means our pin setup displaced Bambu's, and
the button line way is out.

**4. Does opening the port from the printer reset the Core?** Some USB serial setups reset an
ESP32 when a program opens the port. The service has to cope either way (it says `hello` and
waits after every open), but we should know which it is. To be checked with the first build that
opens the port, on the printer.

**5. Do GPIO 3 and 4 fire the D7000?** Needs the shutter cable. Also settles which jack contact is
which.
On 2026-11-27 the cable fired the D7000 from the stock kit's own button, three presses, three
pictures (`hardware/nikon-d7000.md`, Measured). That proves the cable and the kit's shutter
output, not our pins.
Check 11 (2026-11-27) settled the plug's contacts: tip shutter, ring focus, sleeve common. Which
pad of the shield's jack goes to which contact, and our own pins, are still this check.
**Our pins fire it (measured, 2026-11-28):** a XIAO ESP32-C3 wired into the shield (Core out,
`hardware/trigger-shield-pin-map.md`), box firmware 0.2.0 with `board.txt` `xiao-c3-shield`:
`hello` answered `box layer-intervalometer 0.2.0 board=xiao-c3-shield outputs=bluetooth,cable`,
`fire 1` answered `fired 1 bluetooth=ok cable=ok` and the D7000 took the picture, and the
shield's button (GPIO 7) fired the camera too. **The jack pads (measured, the same day, pins
driven by hand):** focus alone on autofocus focused without a picture; shutter alone with the
camera awake took none; focus then shutter took one. So GPIO 4 (L2) is the ring, focus, GPIO 3
(L1) the tip, shutter, and the pin map stands. **Check 5 has passed.** Also learned: on
autofocus in live view a 2 s focus lead lost the shot while the lens still hunted, a 3 s lead
took it; through the viewfinder 2 s was enough (`hardware/nikon-d7000.md`, Measured). The box's 200 ms lead is for manual focus, which the page
already asks for; still open 12 in section 10.

**6. Is there 5 V on the servo header on USB power?** Part C of the mapping sheet.

### Checks on the camera (added 2026-11-17)

These come out of the desk research in `hardware/nikon-d7000.md`, in the order that settles the
most for the least gear: 7 and 8 need only the camera, 9 its USB cable, 10 an afternoon, 11 and
12 the shutter cable and no box, 13 an infrared remote or our own infrared light. Check 11 comes
before check 5: it settles the jack contacts with a piece of wire, before any pin is driven.
Each answer goes under "Measured" in that file, with its date.

**7. What do the camera's menus offer?** Read off the camera: the choices under Custom Setting
c2 (auto meter-off delay; is there a "No limit"?), the choices under c5 (remote on duration),
whether the Setup menu has any USB entry, and the firmware version. The copy of the manual that
was read lost every option list.

**Done 2026-11-27 (measured, read off the camera by Mauricio):** c2 set to 8 s, choices
4 s, 6 s, 8 s, 16 s, 30 s, 1 min, 5 min, 10 min, 30 min and No limit, c5 set to 5 min with choices 1, 5, 10 and 15 min, no USB entry in the Setup
menu, firmware A 1.02 and B 1.03. The rest is in `hardware/nikon-d7000.md`, Measured.

**8. Does the camera release with the dial on remote?** Release-mode dial on the remote
position, then a full press of the camera's own shutter button. The manual says it does not
release. Once the shutter cable is here, the same through the cable. If neither releases,
infrared excludes the cable and the servo on this body, and section 4.6 says so.

**Done 2026-11-27 (measured):** with the dial on remote, the camera's own button and the cable
both only focused, no picture. Infrared excludes the cable and the servo on this body; section
4.6 says so.

**9. Does the camera take a picture over USB?** For the third story only. Camera on the Mac by
its own USB cable, and a tool that speaks the picture transfer protocol. Does the tool see the
camera, does it release it, where does the picture land, does the camera stay awake past its
meter-off delay, and do the camera's own buttons still work meanwhile. The commands are handed
over when this check is taken.
**First half passed on the Mac (measured, 2026-11-29, reported by Mauricio; gphoto2 from
Homebrew):** all three of his cameras are seen in PTP mode and release over USB, with
`capturetarget=1` so the picture stays on the card: Canon EOS 1000D (`--capture-image`, about
1 s, the JPEG on the card; `batterylevel` read as 50%), Nikon D3100 (`--capture-image`, quick,
NEF on the card) and Nikon D7000. On the D7000 `--capture-image` fires at once but returns only
after more than 30 s (it hung on the first tries; the same with the card in the first slot), while `--trigger-capture --wait-event=5s`
returns quickly and reports `FILEADDED _DSC0961.NEF /store_00020001/DCIM/108D7000`, then
`CAPTURECOMPLETE`, plus `ExposureRemaining` (1466, shots left on the card). The two Nikons needed
their USB plug reseated before the Mac saw them (bad contact). Still open: staying awake past the
meter-off delay, the camera's own buttons meanwhile, and the printer's hub (section 4.8).

**10. How long does the camera last unattended?** Its built-in interval timer at one frame a
minute, manual focus and manual exposure, for as many hours as it can be left. Note the battery
level before and after, and whether every frame is on the card. This rehearses a long print with
no box at all.

**11. What does the bare cable do?** Shutter cable in the camera, and nothing on its 2.5 mm plug
but a piece of wire and the multimeter. First the voltage from tip to sleeve and from ring to
sleeve. Then, with the meters off: tip to sleeve alone, ring to sleeve first and then tip, and
both at once. Which of the three takes a picture settles the jack contacts (item 5 of the pin
map's open list), the "both lines together" claim of section 6, and whether a focus lead is
needed at all.

**Done 2026-11-27 (measured, reported by Mauricio):** tip is shutter, ring focus, sleeve common.
The focus line holds about 2.8 V awake or asleep and wakes the camera; the shutter line holds
about 3 V awake and 0 V asleep, and closed alone from sleep it does nothing. Focus first and then
the shutter, or both at once, takes the picture; on manual focus no lead is needed. Closed, about
0.6 mA flows on focus and 1.1 mA at most on shutter. Not tried: the shutter line alone while the
camera is awake. The tables are in `hardware/nikon-d7000.md`, Measured.

**12. Does the first press still fire after hours?** Camera on, cable in, left idle for hours,
then one shot through the cable. This is the worry behind the focus lead and the keep-awake
pulse of section 6.
**Short run (measured, 2026-11-28, reported by Mauricio):** D7000 on manual focus, live view
off, battery full, cable in the shield, XIAO C3 on box firmware 0.2.0 after a RESET; left
untouched from 17:44 to 18:06 (22 minutes), then the shield's button: the picture was taken,
in under a second by his estimate, and a second press was faster still. So the 200 ms focus
lead wakes the camera from its meters-off sleep after 22 minutes.
**Two hours (measured, the same evening):** untouched again from the press at 18:06 until
20:12 (2 h 6 min), then the shield's button: the camera took the picture. **Check 12 has
passed for hours**: on the D7000 the focus lead alone wakes it, so section 6's keep-awake pulse
is not needed on this body. An overnight run (a camera set up long before a print) would add
to it; not required.

**13. What does infrared mode really do?** Needs Nikon's ML-L3 remote, a clone of it, or our own
infrared light. Does remote mode end when the c5 wait runs out, does each shot restart the wait,
does closing ring to sleeve on the cable bring remote mode back the way the camera's own button
does, and which of the two receivers sees a light placed where the box would sit.
**Bench work toward it (measured, 2026-11-28, reported by Mauricio):** a bare XIAO ESP32-C3 on
a breadboard with our own infrared light (TSAL6200 from 5 V through 36 ohm, switched by a
2N2222A whose base gets GPIO 5 through 1 kohm and has a 1 kohm pull-down) and a TSOP38238 on
GPIO 20 for reading bursts back. MicroPython 1.29's `esp32.RMT` on the C3 accepted a 38 kHz
carrier on GPIO 5 (`RMT(pin=5, source_freq=80000000, resolution_hz=1000000, idle_level=0)`).
`firmware/bench/infrared_receiver_check.py` read a television remote cleanly: parts of about
890 and 1810 us, a code of about 25 ms repeated about 90 ms later, which fits Philips' RC-5
(recalled), read 1 to 2 % long. His old Nikon D3100 (broken screen, works) set the receiver off
while autofocusing: irregular lengths with no pattern, most likely its AF-assist lamp, not a
code. **The D3100 has no infrared receiver** (he confirmed), but it has the same accessory
port as the D7000, so it is a second body for the cable, not for this check.
**Our light sends Nikon's release (measured, the same evening):**
`firmware/bench/infrared_shutter_check.py`, `RMT.PULSE_MAX` 32767 (the 63.2 ms gap sent as two
halves of 31600), three presses of BOOT, three releases read back by the receiver, for example
`2016, 27913, 374, 1553, 386, 3537, 385, 63158, 2001, 27953, 413, 1526, 413, 3533, 411` against
the `2000, 28000, 400, 1580, 400, 3580, 400`, gap 63200, sent: every part within a few percent,
both halves and the gap there each time. **The D7000 fires from it (measured, the same
evening):** release-mode dial on remote, quick-response remote, manual focus; the light aimed
straight at either receiver, front or rear, fired the camera at every distance tried up to
3.8 m, and sometimes at 4 m. The burst on file works on this body as captured. **The c5 wait
and the cable (measured 2026-11-29, reported by Mauricio, c5 set to 1 min):** infrared releases
at 0, 50 and 100 s all fired, so each shot restarts the wait. After a quiet spell a release
still fired at 70 s but not after 2 min; a half-press brought remote mode back and the next
release fired. So with c5 at 1 min remote mode ends somewhere between 70 s and 2 min after the
last shot (his guess: the screen's own timeout plays a part; not checked in the manual). After
remote mode had ended (2 min, no fire confirmed), closing the cable's focus line brought it back
and the next infrared release fired. What it means: on the D7000 infrared works through a print
as long as no gap between pictures outlasts the remote wait, so the guide says to set c5 to its
longest; a box with the cable also plugged in can wake remote mode with the focus line before
an infrared release. Still open in this check: off-axis aim. The pin table gains the light on GPIO 5 (D3) when the
infrared output goes into the box.

### A check on the ESP32-S3 (added 2026-11-17, a proposal)

**14. Does MicroPython on the S3 pair with a phone as a shutter remote?** This pulls the risk of
milestone 6 forward, onto a board that is on hand. Phone Bluetooth is the reason the reference
board is an ESP32, and nothing has shown yet that it works. Four steps, and each can end the
check:

1. Flash MicroPython onto the S3 and get its prompt. For the ESP32-S3-N16R8 module that is the
   generic S3 build in its octal SPIRAM variant **(read: MicroPython's download page says a
   board with octal SPIRAM takes that variant; that an N16R8 module has octal SPIRAM is recalled,
   not looked up)**. Note the name each of the board's USB ports shows up under on the Mac. Its
   by-id name on the printer (section 7, other boards) still has to be read on the printer.
2. At the prompt, switch Bluetooth on and ask for pairing with bonding:

   ```
   import bluetooth; ble = bluetooth.BLE(); ble.active(True)
   ```

   ```
   ble.config(bond=True, le_secure=True, io=3)
   ```

   Expected: no error. `ValueError: unknown config param` would mean this build cannot pair,
   and the choice of an ESP32 in section 2 would lose its reason. MicroPython's documentation
   says pairing and bonding are supported with the NimBLE stack on ESP32, STM32 and Unix
   **(read, 2026-11-17)**. `io=3` is "no input, no output": the phone pairs without a code.

   **Steps 1 and 2 passed on 2026-11-17 (measured, reported by Mauricio):** both lines ran
   without an error. The commands he was given flash MicroPython 1.29.0, octal SPIRAM variant;
   the board reports itself as "Generic ESP32S3 module with Octal-SPIRAM with ESP32-S3", so the
   octal SPIRAM variant is what runs, and the N16R8 module does take it.
3. A bench script of our own, `firmware/bench/bluetooth_shutter_check.py` (written and run on
   the S3 on 2026-11-17), makes the S3 show up on the phone as a shutter remote named "Layer
   shutter", pairs with it, and sends the volume-up key when the board's BOOT button is pressed.
   Expected: the phone's camera takes one picture per press. The script prints every
   connection, pairing key and encryption change, and that output is the result.
4. Unplug the S3 and plug it in again; then switch the phone's Bluetooth off and on. Expected:
   the phone reconnects without pairing again, and a press still takes a picture. That is
   bonding, and a box that sits beside a printer for months needs it.

   **Step 3 passed on 2026-11-17 (measured, reported by Mauricio):** with the bench script run
   from the Mac, an Android phone (a Samsung Galaxy S23 Ultra on Android 17, One UI 9.0, noted
   on 2026-11-18; camera app not noted) paired
   with "Layer shutter" without a code and took one picture per press of BOOT, four presses,
   four pictures. The script printed `encryption: encrypted=1 authenticated=0 bonded=1
   key_size=16`: an encrypted, bonded link, unauthenticated as expected with no code. Two things
   in the output, for whoever reads it next:

   - The first key filed (kind 10) is the board's own, filed by the stack as Bluetooth switches
     on, before any phone is near. The phone's keys are kinds 1 and 2. So the script's count of
     keys already on the board includes the board's own: 1 on a first run, 3 once a phone has
     bonded.
   - The script names the events it handles and prints the number of any other. Seen: 4 (a
     read request, one per read of a value), 21 (the packet size agreed), 27 (the connection's
     timing updated), and once 19, which MicroPython's list names an indication received as a
     client and which this script never asks for. Not understood; it did no harm.

   **Step 4 passed on 2026-11-17 (measured, reported by Mauricio):** after the board was reset
   and the script started again, it found 3 keys on the board, the phone reconnected with no
   pairing prompt, the link came up `bonded=1` with no new key filed, and BOOT took a picture.
   He also reported the phone side passing (switching the phone's Bluetooth off and on, as the
   step asks). So the bond survives a reset of the board.

   **Check 14 has passed for Android.** Still open: the camera app, to note; an iPhone (on hand from 2026-11-17, see below); and the XIAO ESP32-C3,
   when it arrives.

   **For the iPhone, the same script.** The board takes one connection at a time and stops
   advertising while connected, and the Android phone reconnects by itself, so its Bluetooth
   goes off for this run. The report is one byte with volume up and volume down as two one-bit
   fields under report ID 1, which is close to the layout a Nordic forum thread found working on
   iOS 16 and later **(read; the thread's final descriptor is cut off, so not the same for
   certain)**. If the iPhone pairs but its camera does not fire, the report map is the first
   suspect.

   **The iPhone, step 3, passed on 2026-11-17 (measured, reported by Mauricio):** it paired
   with "Layer shutter", the link came up `bonded=1`, and BOOT took a picture in the Camera
   app. So the report layout works on iOS too, on whatever version his iPhone runs (model and
   version to note). Not yet run on the iPhone: step 4, the reconnect after a reset.

   **An open fault, found the same day (measured, once):** switching the Android phone's
   Bluetooth off while it was connected made the board's USB port vanish from the Mac: mpremote
   stopped with `OSError: [Errno 6] Device not configured`, and the board answered again only
   after RESET. Earlier the same day the same switch-off had passed. Not known yet: whether the
   board crashed, hung or lost power, and whether the script's "disconnected" line came first.
   The one thing the script does on a disconnect is start advertising again, from inside the
   Bluetooth event handler, which is the pattern of MicroPython's own examples. A box sits beside
   a printer while phones come and go, so this has to be understood before milestone 6, not
   worked around.

   **Run again with a listener on the board's other USB port (measured, 2026-11-17):** the
   vanishing port did not come back. Three disconnects (the Android switched off and on, and a
   phone going away), each followed by advertising again and a reconnect with `bonded=1`, and a
   press that fired. Event 3, a phone writing to the board, showed twice before one disconnect.
   The fault stays open, seen once, cause unknown. The listener caught something else:

   - **The script outlives mpremote.** Ending mpremote on the Mac leaves the script running on
     the board, phone still connected, until the next mpremote command interrupts it. That is
     why the iPhone was still connected when this run started.
   - **Advertising again can fail inside the event handler.** When the next command
     interrupted the old script, the radio stayed on; the soft reboot that followed took it
     down, the phone dropped, and the old handler tried to advertise on a stack going down:
     `OSError: -30`, printed as an unhandled exception in the event handler. The board
     recovered. -30 is likely NimBLE's "disabled" code **(inferred: its error 30 is
     recalled, not looked up)**.

   The bench script was changed for both, the same day: when it is interrupted it switches the
   radio off before it ends, it does not advertise again on the disconnect that causes, and a
   failed advertisement is printed instead of escaping the handler. Whether either finding
   explains the vanishing port is not known: that one happened with the script running
   normally.

   **The changed script on the board, and the iPhone's step 4 (measured, 2026-11-17):** with
   the Android's Bluetooth off, the script started after a soft reboot of the board found 5 keys
   (the board's own and two per phone), the iPhone (an iPhone 17 Pro on the latest iOS of that
   day) reconnected with no pairing prompt and no new key filed, `bonded=1`, and BOOT took a
   picture. Interrupted by the next mpremote command, the script printed `disconnected; the
   radio is being switched off` and `radio switched off`, then stopped, with no `-30`. The
   board then sat at the raw REPL prompt. The mpremote command that interrupted it reported
   `could not enter raw repl` instead of running: most likely the switch-off takes longer and
   prints more than mpremote waits for **(inferred)**. Running the command again is expected to
   work; this is a bench nuisance, not a box fault, since nothing drives the box with mpremote.

   **Check 14 has passed, on the S3, for Android and for iPhone: pairing without a code, one
   picture per press, and a bond that survives a restart.** Still open: the vanishing port
   (seen once) and the same check on the XIAO ESP32-C3. The Android phone is a Samsung Galaxy
   S23 Ultra on Android 17, One UI 9.0 (noted 2026-11-18).

   **A second sign of the same kind of fault (measured, 2026-11-17):** after the run above
   ended with the board at its raw REPL prompt, the next mpremote command received nothing on
   the board's own USB port (`could not enter raw repl`, with empty output), while the
   listener on the second port showed the board answering that very command twice. So the
   board took the input over its own USB and its answers did not come back that way. RESET
   cleared it. Together with the vanishing port, this points at the board's own USB serial
   rather than at Bluetooth **(inferred)**. It matters for the box: the plugin talks to the
   box over exactly that USB serial, so a box that stops answering there must be noticed and
   reported, never waited on.

   **Check 14 on the ESP32-C5 dev board (measured, 2026-11-21, reported by Mauricio with the
   output):** run before ordering a XIAO ESP32-C5, to see whether that board is worth buying
   beside the C3. esptool 5.6.0 read the chip as an ESP32-C5HR8, revision v1.0, 8 MB embedded
   PSRAM, on its native USB (USB-Serial/JTAG), which shows up on the Mac as
   `/dev/cu.usbmodem2101`. MicroPython's generic C5 build was written at 0x2000, not 0x0 as on
   the S3 (the version was not noted; MicroPython supports the C5 from v1.27). Step 2:
   `ble.config(bond=True, le_secure=True, io=3)` ran without an error. Steps 3 and 4 were run
   with the box program and not the bench script, because the C5's BOOT button is GPIO 28
   **(read: Espressif's esptool and DevKitC-1 documents)** and the box watches GPIO 0, the S3's;
   so the shots were typed as `fire <n>` at the box program, the way the printer sends them, with
   no change to the code. `hello` answered `box layer-intervalometer 0.1.0 board=esp32-s3
   outputs=bluetooth` (the board name is fixed in `box_main.py` until there is a pin table per
   board). `fire 1`, then `fire 2` (after a RESET, as step 4 asked; not confirmed), then
   `fire 3` after the phone's Bluetooth was switched off and on, each answered
   `fired <n> bluetooth=ok`, and the phone took all three pictures. Whether the phone asked to
   pair again after the RESET was not said, and the phone was not noted. **Check 14 has passed on
   the C5 for pairing and one picture per shot**; the bond across a restart is all but shown (the
   shots after the RESET and after the phone's Bluetooth came back went out on an encrypted link,
   with no pairing mentioned). What it settles: the XIAO ESP32-C5 is a candidate for the box
   beside the XIAO ESP32-C3, and ordering one is now up to him.

   **Check 14 on the XIAO ESP32-C3 (measured, 2026-11-28, reported by Mauricio with the
   output):** esptool read an ESP32-C3 (QFN32) revision v0.4, 4 MB embedded flash, on its native
   USB (USB-Serial/JTAG), `/dev/cu.usbmodem2101` on the Mac. MicroPython 1.29.0
   (`ESP32_GENERIC_C3`) written at 0x0. Step 2: `ble.config(bond=True, le_secure=True, io=3)` ran
   without an error. The XIAO does not bring out GPIO 0, so for this run the board got a copy of
   `box_main.py` with `TEST_BUTTON_GPIO = 9` (the XIAO's BOOT, **read: Seeed's wiki**); the repo
   still says 0 until the pin table per board. Step 3 with the bench script and the Samsung S23
   Ultra: 1 key at the start (the board's own), the phone paired with `Layer shutter 12:34`
   without a code, keys of kinds 1 and 2 filed, the link `encrypted=1 authenticated=0 bonded=1
   key_size=16`, and BOOT took a picture. Step 4, after a RESET: 3 keys found, the phone
   reconnected with no pairing prompt and no new key filed, `bonded=1`. Unhandled events 4, 21 and
   27 showed, harmless (a read request, the MTU exchange and a connection update, by MicroPython's
   numbering as recalled). **Check 14 has passed on the XIAO ESP32-C3 for Android: pairing, a
   picture per press, and the bond across a restart.** After the restart BOOT took a picture
   (`press 1 sent`). The phone's Bluetooth switched off and on while connected: the board logged
   `disconnected; advertising again`, the phone reconnected bonded with no prompt, `press 2 sent`
   took a picture, and the board's USB port stayed alive (the S3's USB fault did not show).
   Event 19 showed around the drop, as once on the S3, harmless. Not yet on the C3: an iPhone.

If the stock kit is at hand, one more reading costs nothing: pair it with the Mac as
`BBL_SHUTTER` and press its button. If the Mac's volume goes up, the kit sends the same key.

What this check does not settle: the XIAO ESP32-C3 is a different chip on the same Bluetooth
stack, so it runs again on the XIAO when that arrives (it did on 2026-11-28 and passed, above). And phones differ in what their camera
takes for a shutter key; an iPhone is the pickier case **(read: a Nordic forum thread on iOS
16)**.

## 9. Milestones

Each is something you can install or run and see working.

| Milestone | What exists at the end |
| --- | --- |
| 0 | The repo: manifest, a service that answers `/health`, the nginx location, `scripts/check.sh` green, manifest tests in place, a `.b3` that installs. **Written as 0.0.1 on 2026-11-16 and built into an unsigned `.b3`.** Sent to a tester with a U1 on 2026-11-17 (eight-step sheet); **his report, relayed by Mauricio on 2026-11-25: tested, and "Uninstalled the layer intervalometer with no issues."** The other steps were not reported one by one |
| 1 | Box firmware that answers `hello` and `fire` from the Mac. **Since 2026-11-17 this is the S3 with its Bluetooth output: `firmware/box/box_main.py`, tested on a development machine and under MicroPython for Linux, then on the S3 on 2026-11-17: `hello` answered, and `fire 1` typed at the board's prompt took a picture on a paired phone.** The cable output follows on the XIAO |
| 2 | The service finds the box (on the Mac first, then on the printer) and the page shows it. **Written as plugin 0.0.2 on 2026-11-17**, with the box starting by itself from `firmware/box/main.py`; tested against pretend boxes on pseudo-terminals, then on the Mac against the S3 on 2026-11-17 (`--box-port`): the page showed the box found, board, firmware 0.1.0 and the bluetooth output. **On a U1 with 0.0.5 on 2026-11-19 (measured, see 2b): "Box found."** |
| 2b | A working test shot button on the page. **Written as plugin 0.0.3 on 2026-11-18**: the button is live while a box is found, posts to the guarded `/test-shot`, and the page shows each output's result ("sent" for Bluetooth `ok`, never "taken"). Tested against pretend boxes on pseudo-terminals and end to end in the VM. **On the Mac against the S3 (2026-11-18, measured):** the box was found, the button and the curl both fired the camera, and the page said "The box did not answer" every time, with the phone's Bluetooth on or off. Cause (inferred from the code and the symptom; the bytes were not watched): `SerialLine.read_line` read the port once and gave up on a line that had arrived only in part; `hello` had been getting through only on its second asking. **Fixed in 0.0.4**, with a pretend box that answers in pieces. **0.0.4 on the Mac against the S3, the same evening (measured, reported by Mauricio):** with the phone's Bluetooth on, the button said "The box answered. ... bluetooth: sent." and the phone took the picture; with it off, "bluetooth: no phone is connected to the box."; the curl answered `{"outcome": "fired", ... "outputs": {"bluetooth": "no-phone"}}` and then `"ok"`. **Milestone 2b passed on the Mac**; not yet on a printer. **0.0.4 on a U1 (2026-11-19, measured):** installed and served; the S3 on the hub was listed as `usb-Espressif_Systems_Espressif_Device_...`, "not a box name", so no box was found. **0.0.5 adds that prefix.** **0.0.5 on the same U1, the same day (measured, his photos):** "Box found." with board esp32-s3, firmware 0.1.0, outputs bluetooth, on the `usb-Espressif_Systems_Espressif_Device_...` port; the button said "The box answered. Shot 2. bluetooth: sent." and the phone took the picture. **Milestone 2b passed on a printer** |
| 3 | The service follows a print and fires per layer; the shot record shows asked, confirmed, missed. **Started 2026-11-18, before 0.0.3 ran on a printer:** `print_status`, `print_tracker` and `shot_policy`, plain logic with tests. **Written as plugin 0.0.6 on 2026-11-19:** `moonraker`, `shot_record`, `print_follower`, wired in `cli`; the page shows the print and the record. Tested against a pretend Moonraker on loopback and with whole prints fed to the follower. **On a U1, 2026-11-21 (reported by Mauricio):** box found, the print's start seen, a shot sent per layer and the pictures taken. The end of a print, the frame at print end and the counts were not seen that day. **On Mauricio's own U1, 2026-11-24 (reported by him on 2026-11-25), a 6-layer print with the S3 on the hub and Bluetooth to a phone: 8 pictures on the phone. Milestone 3 passed on a printer** (his call). 8 is what the code predicts when the slicer reports layers 1 to 6: layer 0, the empty bed, + 6 layers + the frame at print end (inferred; it also assumes no test shot was pressed). The version was not said; 0.0.6 is the only build that follows a print. Not seen: the record line, the log, the time from a layer change to its shot |
| 4 | The settings page, and the frame at print end. **Written as plugin 0.0.7 on 2026-11-25** (scope your call that day: the switch, every N layers, the minimum gap, the frame at print end as a setting, the shot record in a file; the time modes come later): `settings`, `settings_store`, `json_file`, `shot_spacing`, `shot_record_file`, `/settings` GET and POST behind nginx's guard, a settings section on the page. Tested with plain-logic tests, over HTTP, and end to end in the VM (the real service, a pretend Moonraker, a pretend box on a pty): with pictures off a 4-layer print fired nothing and counted 5 due; after switching on with every 2 layers and a 1 s gap, a 6-layer print fired layers 0, 2, 4 and the last frame; settings and record read back after a restart. **On Mauricio's own U1, 2026-11-25 (reported by him): installed over 0.0.6 with Take pictures off; a print with it off took no pictures; switched on with every 2 layers, the 6-layer print gave 5 pictures (layers 0, 2, 4, 6 and the last frame, as predicted); two quick test shots kept the gap; after a reboot the settings were still there. Milestone 4 passed on a printer.** Not reported: the shot record after the reboot, the log |
| 4b | The two time modes of 2026-11-21. **Written as plugin 0.0.8 on 2026-11-25** (your calls that day: 10 s defaults, auto-stop after 8 h, two choices when a print starts under the timer, the print clock starts with the print when no layer is reported). Tested with plain-logic tests, over HTTP, and end to end in the VM (the real service, a pretend Moonraker, a pretend box on a pty): by time every 3 s, a print of 4 s at layer 0 and 13 s at layer 1 gave the layer 0 frame, four pictures by time from layer 1 and the last frame; the timer every 2 s gave 4 pictures in 7 s idle; set to pause, it stopped once the follower saw a print (two shots fell in the few seconds before that) and went on after it; stop answered `stopped`. **On Mauricio's U1 on 2026-11-26 (measured, his report): passed.** Installed over 0.0.7 with the settings kept and every section shown; by time every 10 s on the 6-layer cube (about 113 s of printing): the empty bed, 11 pictures from layer 1 and the last frame, "13 shots asked, 13 sent"; the same print paused for about a minute: no burst on resume, 12 shots asked and sent; the timer idle: a picture at once, one every 10 s, and the run line "stopped from this page". The timer set to pause during a print was not tried on the printer. Why 12 and not 13 with the pause, read from `interval_clock.py`: the seconds left carry over a pause, but each picture fires at the first tick (1 s while following) past its due time and the next interval starts in full from there, and up to a tick is lost at each edge of the pause; about 110 s of counted time sits on the edge of 11 pictures. **0.0.9 (written 2026-11-27):** time mode's opening frame at the
print's start instead of at layer 0, and an `interrupted` ending checked against Moonraker's job
history (section 4.4 and section 10, still open 9). **On the Ender 2 Pro the same day (measured,
run by hand from `/tmp`, his report):** a 75-layer Voron cube, sliced with layer numbers, by
time every 10 s: the start shot as the print started, the first time shot at layer 1 about two
and a half minutes later (heating not filmed), then one every 10 s; cancelled at layer 4: "6
asked, 6 sent", ended `cancelled` from the history. Not yet on the U1 |
| 4c | The standalone install of section 4.9 (the number is a proposal): the installer and the uninstaller in `standalone/`, the tarball, tests against a fake root; then on the second U1, stock and without Bespok3d, and on the Ender 2 Pro. **Designed and written 2026-11-27** (33 tests against pretend printers and the real tarball; section 4.9 says what was written). **Installed on the Ender 2 Pro the same night: running, its page and health answer through nginx**; not yet a test shot, a reboot, the uninstall, or a U1 |
| 5 | Servo output. **Box firmware 0.6.0 written 2026-12-03** (the carrier's GPIO 10, his MG90S on J2; rest 1500 us, press 1000 us, 300 ms per move, 200 ms held, all proposals until a mount is measured). The bare servo followed the bench check on the soldered carrier the same night (`firmware/bench/servo_check.py`). Plugin 0.0.26 written the same night for it: the servo fires only once ticked (the setting `outputs_on`, his call: off by default, since a box cannot tell whether a servo is plugged in), and a `fired` line is waited for up to 5 s instead of 2 (a shot with the cable, the servo and four codes takes about 2.3 s). 0.0.25 could not switch the servo off. **The radio question of 0.5.x answered (measured, 2026-12-03):** 0.6.0 as source left 44 KB free and a largest block of 30 KB at the radio's first try, and every try failed; built to `.mpy` (`firmware/build-box.sh`), the same firmware started its radio on his U1's power-up |
| 6 | The XIAO on the shield, and phone Bluetooth. The Bluetooth half worked on the S3 with an Android phone and an iPhone, bond included (check 14 of section 8, 2026-11-17); its advertisement, report values and bond store are in `firmware/box/` with tests |
| 7 | A macro that parks the head and asks for the shot, for a clean frame (moved before the fund, 2026-11-29). **Written as plugin 0.0.14 and the companion package `layer-intervalometer-park` 0.0.1 on 2026-11-29** (section 4.10): the macro in `park-macro/`, the arming in `park_arming.py`, `moonraker_script.py`, `printer_reach.py`, `parked_shots.py`, the plan card's rows. Tested with readings shaped as his U1's and the sliced cube's, and against a pretend Moonraker; the page walked in Chromium. **Since validated on his U1 and on the Ender 2 Pro (his word, 2026-12-03): the head moves to the back for each shot; the earlier timelapse videos were made that way** |
| 8 | Second story: the web request output of section 4.7 |
| 9 | Infrared output, on our own carrier board. **Box firmware 0.3.0 written 2026-11-29** (board `xiao-c3-carrier`, the light on GPIO 5, Nikon's release). **Passed the same day on his U1: a cube per layer, 8 asked, 8 sent, through infrared to the D7000.** The carrier board itself (perfboard) is still to build |
| 10 | Third story: the camera on USB output of section 4.8. **Written 2026-12-01** as the companion package `layer-intervalometer-usb` 0.0.1 (`usb-camera/`) and plugin 0.0.19, which finds it as one more box; not yet run with a camera |

Milestone 8 depends only on milestone 3 (following a print), not on any hardware, so it can be
taken at any point after that. It is the one output that can be built and tested with nothing on
the bench.

Every milestone ships with its tests and its `doc/README.md` and `doc/CHANGELOG.md` changes, and
ends with the gate run and a statement of which checks actually ran.

## 10. Decisions

Made on 2026-11-16:

- **The name:** Layer Intervalometer, plugin `layer-intervalometer`, repo `Layer_Intervalometer` (named `B3_Layer_Intervalometer` until 0.1.1; GitHub redirects the old repo links, and a page in `Mauker1.github.io` forwards the old video tool address). The video tool's home is https://mauker.com.br/tools/timelapse-video-maker/ from plugin 0.1.2 (0.1.1 links to the repo's own Pages copy, which stays as a mirror).
- **The service port:** 8096, to be changed if it turns out to clash with a plugin in a repo that
  was not in view.
- **The repo:** on the maintainer's own GitHub account. It started private and was published in
  December 2026, with a fresh history.

Made on 2026-11-18:

- **Layer 0 gets a shot**, so the timelapse opens on the empty bed (section 4.4).
- **One more shot after the print is over, whether it completed, was cancelled or failed**
  (section 4.4): those timelapses show why something went wrong.

Made on 2026-11-19:

- **0.0.6 shoots every print while a box is found**, with no switch until milestone 4's settings;
  unplugging the box stops it (section 4.4).
- **The shot record lives in memory** until then: the last 10 prints, cleared by a restart.

Made on 2026-11-25 (milestone 4, plugin 0.0.7):

- **Milestone 4 carries every N layers; the two time modes come later** (answers open question 5).
- **Take pictures starts off**, on a fresh install and on the update from 0.0.6 alike.
- **A shot due inside the minimum gap waits, then fires**; it is not skipped.
- **The settings are changed on the plugin's own page**, kept by the service in a file, applied
  at once; not in the app's plugin config.

Made on 2026-11-25 (the time modes, plugin 0.0.8):

- **10 s by default** for time during a print and for the free-running timer.
- **The timer stops by itself after 8 hours** unless set otherwise.
- **Two choices when a print starts while the timer runs:** both fire (default), or the timer
  pauses while printing.
- **Without layer numbers, time mode starts its clock with the print.**
- Later sessions, by his word: the standalone install's design, and design guidance for the
  settings page, which works but is plain.

Made on 2026-11-21 (section 4.4, shot modes):

- **Three shot modes:** per layer with a configurable every N layers; time during a print; and a
  free-running timer detached from any print, for timelapses of assembly and the like.
- **What happens when a print starts while the timer runs is a setting**, defaulting to both
  firing.
- **The box stays simple:** it answers fire events and nothing more; every mode's timing lives
  in the service.

Made on 2026-11-27 (the standalone install, section 4.9):

- **The standalone installer lives in `standalone/` in this repo, written in Python** (standard
  library only), packed with the service into one tarball and tested by the gate.
- **On a stock U1 the installer turns the write layer on itself**, after the user says yes, with
  the Wi-Fi config kept in `/userdata` first.
- **The standalone install and the `.b3` are one or the other on a printer**, never both.
- **Tested on the second U1** (stock, without Bespok3d) **and on the Ender 2 Pro.**
- **Each box has a name of its own** (asked for by Mauricio, so boxes on several printers near
  one phone are told apart): `Layer shutter` and the last two bytes of the chip's base address,
  `Layer shutter AB:CD`, read from the Wi-Fi station's address with Wi-Fi left off (box 0.1.2;
  0.1.1 used `machine.unique_id()`, see below). On a board with the built-in USB
  unit (the C3, the C5, the Core) that is also the end of the USB name the plugin's page lists,
  so the page and the phone show the same ending; the Bluetooth address itself ends two higher
  (recalled, not checked). With the other fields the whole name is one byte over the 31 of an
  advertisement, so the advertisement carries it shortened to `Layer shutter` and the scan
  response carries it whole; the GATT device name is the whole name too. **Box firmware
  0.1.1.** Tested against the stand-ins and under MicroPython 1.22 for Linux. **On the C5 the
  same day (reported by Mauricio):** copied with mpremote; at first the iPhone saw nothing,
  because his Samsung, bonded with the box earlier, had reconnected by itself, and a box with a
  phone connected does not advertise (one phone at a time, by design). Once the Samsung forgot
  the box, the iPhone found it. For the user guide: a box serves the one phone that reaches it
  first, so a phone that should no longer use it has to forget it. **The iPhone listed `Layer
  shutter FF:..`** (the fourth byte of its address after `FF:`, left out here): the whole name, so the scan response is read, but not the `AB:CD` that ends
  the C5's USB name, so `machine.unique_id()` on the C5 is not the 6-byte base address assumed
  above. **What the C5 reports (measured, mpremote, 2026-11-27):** `machine.unique_id()` 6 bytes,
  the base address's first three bytes, then `fe:ff`, then its fourth byte (a longer identity cut
  short, so the name ended `FF:` and that byte); the Wi-Fi station the base address itself, as
  in the USB name, ending `ab:cd`; Bluetooth the base address plus 2, ending `ab:cf`. **Box firmware 0.1.2** reads the Wi-Fi station's address
  (`network` added to the modules the box may import) and never switches Wi-Fi on; a test holds
  the name to it against a `unique_id` laid out like the C5's. **On the C5 (his report,
  2026-11-27): the iPhone listed `Layer shutter AB:CD`.** **On the S3 (measured, the same night,
  copied from the Mac):** the board reports 0.1.2 and works its name out as `Layer shutter 56:78`
  (`remote_name_of_this_board()` run on the board). Started for 15 s with no phone near, it
  advertised and nothing connected. A second `mpremote exec` right after the radio was switched
  off could not enter the raw REPL, as seen in check 14; RESET cleared it.
  **The iPhone and a stale bond (measured, the same night):** his iPhone had paired with this S3
  as `Layer shutter` on 2026-11-17. After 0.1.2 it still listed `Layer shutter`, also after
  "Forget This Device". Tapped to connect with the box program running, it connected, dropped
  soon after, and **the board went silent**: its port stayed on the Mac, but opening it hung
  until Ctrl-C, the third sign of the USB fault of check 14 and again right after a phone
  dropped. RESET brought it back (`print('alive')` answered). Then the board's keys were moved
  aside (`bluetooth_secrets.json` renamed to `bluetooth_secrets-2026-11-27.json` on the board,
  so the Android's bond went with them), the bench script run, the iPhone paired: a new bond
  (keys kind 1 and 2, `encrypted=1 bonded=1`), BOOT sent press 1, then a disconnect and
  advertising again, with no hang. The iPhone then listed **`Layer shutter 56:78`, connected**.
  So the drop most likely came from the board still holding the keys of a bond the iPhone had
  forgotten (inferred: fresh keys on both sides paired cleanly), and the name from the iPhone's
  own records of that old pairing (inferred). What a box needs from this: a way for the user to
  make the box forget its phones (proposal: a long press of the box's button; it collides with
  section 6's "hold the button at power-up" way in, so one of the two moves), and the user guide
  to say forget on both sides. The silent USB stays the open fault; next time, a listener on the
  board's second USB port. Still to see: Android pairing again with the S3.
- **Time mode takes a picture right when the print starts when the printer reports no layer
  numbers** (his call, after the Ender run of section 4.9: without layer numbers the clock starts
  with the print and the empty bed was missing). **Built in 0.0.9**, for every printer: the
  opening frame at the start takes the place of the layer 0 frame in time mode (section 4.4).

Made on 2026-11-29 (box firmware 0.3.0, the infrared output, and the page):

- **The infrared light goes on a board name of its own, `xiao-c3-carrier`**, the carrier board's
  pin table, rather than a bench-only name; the breadboard runs as it until the perfboard exists.
  The XIAO on the shield gets no light: its D3 goes to no hole we know.
- **The order of a shot is phone, cable, light:** the cable's focus line brings the D7000's
  remote mode back after it has run out (check 13), so the light that follows is heard.
- **The page (his call):** B's single column for phones, A's cards for computers, the timeline
  later as a screen of its own; mockup D in `notes/ui-mockups/`. The page is rebuilt to it as
  plugin 0.0.10.

Made on 2026-11-28 (box firmware 0.2.0, the cable output):

- **The box learns its board from a one-line file on the box, `board.txt`**, copied with the
  program: the chip alone cannot tell a XIAO C3 on the shield from one on a breadboard, and only
  the first may drive the shield's lines. No file, or a name the table does not know, runs as the
  S3 did: Bluetooth only, no pin driven. Names: `esp32-s3`, `esp32-c5`, `xiao-c3`,
  `xiao-c3-shield` (and `xiao-c3-carrier` since 0.3.0).
- **The focus lead stays 200 ms** (open 10 above).
- **The test button fires every output the board has**, the cable included, as `fire` does.
- **A way to clear the box's pairings is required before shipping** (his call, the same
  evening). Today the keys file has to be renamed by hand over mpremote. How is open: a long
  press of the box's button collides with the planned "hold the button at power-up" way back in
  (section 6), so one of the two moves; a page action that sends a line to the box is the other
  candidate. The guide's pairing section waits on it.
- **Plans added the same evening (his word):** reach out to PCBWay for a sponsorship of this
  project, at least the PCBs of the carrier board; schematics and a bill of materials for the
  box are part of the release, beside the guide; an API for other camera kinds (Wi-Fi cameras,
  Home Assistant, cameras that stream), which takes in the web request story of section 4.7,
  not blocking the release.
- **Ideas taken into the plan (his calls, the same evening):**
  1. **Parked-head shots**, before the fund (milestone 7 moves up): a Klipper macro in the
     slicer's per-layer timelapse G-code parks the head, asks for the shot, returns. First, check
     what Orca and Snapmaker Orca already offer for this.
  2. **Choose the video length, not the interval:** the plugin reads the file's layer count and
     estimated time and works out the shots (every N layers, or seconds). It works with parking:
     the plugin hands N to the macro at print start (a macro variable), and the macro parks only
     on the layers that are due. Time mode can park only at the next layer change after a shot
     falls due.
  3. **Lights for the shot:** switch the chamber light on for each shot (always present on the
     U1; looked for on a generic Klipper printer), and possibly an RGB LED. To think through.
  4. **A status LED on the box** (pairing, ready, a flash per shot, error), on the carrier board.
     He thinks he has one; to look for.
  5. **A picture on failure**, sent as a notification: through a notification plugin already on
     the printer when there is one (noon92's pushraker for Bespok3d, released as 0.4.2 on
     2026-11-28), with our own self-contained sender when there is none.
     **What was found (2026-11-28 night):** in Orca and Snapmaker Orca the "Special mode:
     Timelapse" choice (Bambu's smooth timelapse) is hidden, "requires a Bambu Lab printer"
     (his screenshots). A Snapmaker forum thread ("Smooth Timelapse Mode with Fixed Printhead
     Position", January to October 2026, read) points instead at Snapmaker Orca's **Timelapse
     G-code** printer setting (machine G-code run at each layer change) for a park macro: save
     position, move away, shot, wipe, return. **The field is there** in his Snapmaker Orca's printer
     settings, empty by default, just above "Change filament G-code" (his screenshot, 2026-11-29).
     The same thread names: on a toolchanger the head is already parked at a tool change, so a
     shot there costs no time; on one nozzle, parking costs time and may leave a blob (retract
     before the move, wipe after); moonraker-timelapse's park options (position, dwell, every N
     layers) as prior art; and **an open-source "ESP32 Timelapse Box"** (a capture command per
     layer from Snapmaker Orca, run by Klipper, tested on a Sony ZV-E10), read below.
     **Read on 2026-11-29 (forum thread
     https://forum.snapmaker.com/t/open-source-engineering-preview-esp32-timelapse-box-external-camera-smooth-timelapse-for-u1-and-klipper/42645
     and https://github.com/MOVIBALE/esp32-timelapse-box):** by Fat_cat (MOVIBALE), posted
     2026-07-25, v0.1.0 "engineering prerelease", GPL-3.0-only, 3 stars. An ESP32-S3 on Wi-Fi
     reads capture events from Moonraker (a Klipper macro `ESP_TIMELAPSE_SHOT` bumps a counter
     the box watches) and fires a **Sony camera over Sony's own Bluetooth remote protocol** (ZV-E10
     validated; Canon, Fujifilm, Nikon, Ricoh scan and pair only); an ESP32-C3 MicroPython route
     with the Bambu kit's GPIO/HID behaviour; a browser configurator over Web Serial. Shots come
     from the slicer: an unofficial Snapmaker Orca 2.3.5 build adds Traditional and Smooth modes;
     Smooth finishes the layer and the prime tower, parks, shoots, returns (the tower catches the
     ooze). 135 of 135 frames on a U1 multi-material print. Where ours differs: the box sits on
     the printer's USB (no Wi-Fi setup, no credentials on the box), cable and infrared work with
     most cameras that have either, any phone's camera app over a HID remote, shots decided on
     the printer from the print's own progress with the stock slicer (per layer, every N, by time,
     a free timer, the frame at the end), a page with the shot record, installs through Bespok3d
     or standalone. Theirs has what ours lacks today: a camera maker's own Bluetooth protocol
     (Sony), and smooth parking through the slicer with a prime tower.
     **The limit of parked shots, accepted (his call):** shots only at layer changes, so the
     most frames a print can give is its layer count (120 layers at 30 frames a second is 4 s of
     video). The page says so when a video length is chosen, before the print.
     **His calls (2026-11-29):** a first version of parked shots before the fund even if the part
     shows artefacts at first; the finish comes later. He will ask around for more cameras to
     test. What sets the project apart, in his words too: many cameras (cable, infrared, phones),
     the servo output later, several boards supported, and use **without a printer** (the
     free-running timer today; to look at what a printer-less setup needs, for example the
     service on a plain computer without Moonraker, or a timer on the box itself).
     **A standalone box with a small screen and simple controls** (his idea, 2026-11-29), so the
     box runs simple programs by itself: an interval with a count, a delayed start, and on the
     cable a long exposure held open (bulb) and bulb with an interval (star trails). Feasibility
     (proposed): a 0.96 inch I2C OLED (SSD1306, a driver MicroPython ships) and two or three
     buttons, or a rotary encoder. The XIAO C3 has few spare pins once the outputs are placed
     (D4 and D6 are free on our map; D7 is free once the bench receiver goes; D9 is the BOOT
     button and can be one of the controls; D0 and D8 are strapping pins, inputs only with care),
     so the carrier board fixes the map, or the XIAO ESP32-S3 Plus he has is the box with more
     pins. The XIAO's own battery pads and charger allow a small LiPo, which beats a power bank
     (many switch off at the box's low draw). The box would run standalone when no printer has
     said `hello` since power-up, or by a menu choice. Later.
     **His call (2026-11-29): this is box V2**, likely on the XIAO ESP32-S3 Plus for the extra
     pins and memory; details to discuss later. For the controls on few pins (proposed): an I2C
     port expander or an I2C encoder module on the screen's own two wires (no extra pins), or
     several buttons on one analog pin through a resistor ladder (an ADC1 pin; on the C3 those
     are GPIO 0 to 4, most already taken). A key matrix costs more pins than it saves at this
     size. The infrared receiver is bench-only and is not on the box; keeping one would only make
     sense for a "learn a remote" mode, an idea, not planned.
     **His calls (2026-11-29):** controls on the screen's I2C wires (an expander or an I2C
     encoder module); **two versions of the box**: the base box (USB, driven by the printer) and
     the **Standalone** box, with screen and controls. He has an SSD1306-type screen on hand.
- **UX and UI must be good before the release (his call, 2026-11-29):** today's page is a plain
  document with long prose, and that will not do. Steps: research good examples (the timelapse
  panels in Mainsail and Fluidd, Octolapse, Bambu Handy, camera makers' intervalometer screens,
  his own B3 plugin pages), then a clickable mockup to react to, then the page rebuilt to it.
  Proposed directions: a status-first top (state, box, outputs, one big Take pictures switch and
  the test shot beside it); a live print card (layer X of Y, shots sent and planned, next shot
  in, a strip of ticks per shot); the video length planner as a slider with the frame count; a
  mode switch (per layer, by time, timer) with advanced settings folded away and help as short
  hints instead of paragraphs; a first-run checklist (box found, test shot, camera on manual
  focus, slicer writes layer numbers); the serial device list under diagnostics; the look of
  Mainsail and Fluidd, light and dark, good on a phone. Still served as one self-contained page
  by the standard-library service, nothing from the internet.
  **Research done and three mockups made (2026-11-29, night):** `notes/ui-mockups/RESEARCH.md`
  (git-ignored: Mainsail and Fluidd timelapse, Octolapse, Timelapse+, timelapse calculator apps,
  an intervalometer app, Bespok3d's design tokens; what to borrow and what to avoid) and
  `notes/ui-mockups/index.html`, three clickable directions on one made-up print: **A, control
  panel** (cards in a grid, Mainsail-like), **B, guided** (one column, phone first, a big shutter
  button, three steps), **C, timeline** (the print drawn as a strip of planned and sent shots,
  tabs under it). Also published privately as an artifact. His choice (or a mix) to come.
  6. **A live preview from the printer's own camera:** a low-resolution frame from its webcam at
     each shot, a rough timelapse on the page while the real pictures stay on the camera. The
     first user of the camera API.

Still open:

1. **How the firmware reaches a box in the long run:** copied by hand with instructions in the
   README, or carried by the plugin and written to the box from the settings page. The second is
   friendlier and is more code that touches a device.
2. **Direct pins or button line on the stock Core**, once check 3 of section 8 has an answer. If
   it works, the button line gets phone Bluetooth on day one.
3. **Language:** English only for version 1, or English and Brazilian Portuguese from the start
   as in the scheduler.
4. **The release workflow:** not written yet. It needs the signing key's fingerprint and a
   decision on where this plugin is listed, and it is not needed to build and sideload a `.b3`.
5. ~~Which milestone carries the two time modes~~: answered on 2026-11-25, a milestone of their
   own (4b, plugin 0.0.8).
6. **A tighter cadence for the time modes** (raised 2026-11-26, for later): a picture fires at the
   first once-a-second check after it is due, and the next interval counts from there, so each
   interval is 10 to 11 s and a 113 s print gave 11 pictures by time, 12 with a pause. Carrying
   the overshoot into the next interval would hold the average at exactly the interval (a picture
   can still be up to a second late). Small: one line in `interval_clock.py` and a test. To be
   judged on a real print's results first.
7. **A near-immediate shot on a layer change** (raised 2026-11-26, for later): subscribe to
   Moonraker's websocket so the layer change is pushed, instead of reading `print_stats` once a
   second (section 4.4 accepts up to a second late for version 1). Larger: a websocket client in
   the standard library, with reconnects. Milestone 7 (parked head) does more for a clean frame.
8. **Making the video from the pictures** (raised 2026-11-26, to be discussed; section 11 has it
   out of version 1): where to render it. The pictures are on the camera's card or the phone, not
   on the printer, and rendering on the printer competes with the print; the user's computer (the
   app, say) or a guide with a tool are the candidates. Your idea (2026-11-26): a small local web
   app or service on the user's computer that takes the pictures and makes the video.
   **His call (2026-11-28):** to come back to, and once chosen, done; existing tools are to be
   looked at first, and making our own stays an option. The guide's video section waits on it.
   **His calls (2026-12-03 and 2026-12-05):** ffmpeg in the guide for now, and our own tool too: a
   web page in this repo that makes the video on the visitor's own machine (WebCodecs), published
   with GitHub Pages. First version: the pictures in shooting order, frames a second, 1080p or up
   to 4K, the last picture held for a few seconds, a preview, the MP4 to download; our own MP4
   writer rather than a library. **Written 2026-12-05 as `video-tool/`** (its README); checked in
   Chrome against a pretend card (measured: ffmpeg decodes the made file clean, 61 pictures at
   4608 x 3072 in 6 s), and works in Chrome on his Mac at 1080p and 4K (his word, 2026-12-05). On a real print's
   pictures too (31 D7000 pictures of a parked cube, 4K, 24 a second, 2 s hold: 3760 x 2490,
   level 5.1, 79 frames, decodes clean). Safari on his Mac made a 4K video too (another set, of 3696 x 2448 pictures: kept at
   that size, not enlarged, 79 frames, decodes clean). Not yet in Firefox; not public
   until the repository is. Left for later: crop and rotate, deflicker.
   **Not served from the printer (measured 2026-12-05):** browsers expose WebCodecs only in a
   secure context (https, or localhost). The same page from a network address over plain http
   had no `VideoEncoder` in Chrome, so bundling it into the plugin would not work without https on
   the printer. The page says so and gives the published address. **The plugin's page links to it
   instead, since 0.0.28** (his call): "Make the video" in the Recent prints card.
9. **A cancel recorded as `interrupted` on a generic Klipper printer** (seen 2026-11-27 on the
   Ender 2 Pro, section 4.9): the `cancelled` state passed in under the 1 s between readings.
   Proposal: when a print goes from printing to standby, ask Moonraker's job history for how
   that job ended before calling it interrupted. Small, and only the record's wording is at
   stake: the frame at print end is taken either way.
   **Moonraker's history on the Ender had it right (measured, 2026-11-27):**
   `/server/history/list?limit=1&order=desc` answered the same file with `"status":
   "cancelled"`, a `start_time` about 5 s before the service saw the print start (the idle
   reading is every 5 s) and an `end_time`. So the newest job with the same file name, ended
   after the print was seen to start, is the one to ask. Mainsail's own `CANCEL_PRINT` macro
   is in use there; what puts the state back to standby so fast was not found. **The U1's
   Moonraker keeps a history too (measured, his U1, 2026-11-27):** the same query answered the
   6-layer cube of 2026-11-26 as `"status": "completed"`, with its start and end times.
   Where no history answers, the print stays `interrupted` as now. **Built in 0.0.9**
   (`job_history.py`: one GET of `/server/history/list?limit=1&order=desc`, only for an
   `interrupted` ending, believed only for the same file and an end after the print was seen to
   start; `completed`, `cancelled` and `error` map to the tracker's words, anything else stays
   `interrupted`). The same metadata says that 10 minute cube is a one-layer file,
   `layer_count` 1, object height 0.2 mm.
10. ~~The focus lead's default~~: answered on 2026-11-28, 200 ms kept (box firmware 0.2.0).
11. **A reboot between the write layer and the install on a U1?** (raised 2026-11-27, from
    `S01aoverlayfs`): the flag is only read at boot, so files written after it is set should be
    kept, and one run could do everything. Bespok3d's enrollment reboots at that point; whether
    that reboot does something the install needs (beyond the Wi-Fi config) is not known. To try on
    the second U1.
12. ~~A focus lead for autofocus users?~~ Answered on 2026-11-28 (his call): **manual focus is
    recommended, autofocus is supported with caveats**, stated in the guide and on the page; no
    focus lead setting for now (no `configure`). The caveats, from check 5 and 11: use the
    viewfinder, not live view (live view's focus took over 2 s, the viewfinder's under 2 s);
    a shot can be lost while the camera still hunts, and the box reports `cable=ok` all the
    same; a focus that fails may still release, out of focus; a well-lit, contrasty
    subject helps. All of this was measured on one body, the D7000; the guide tells users of
    other cameras to check their camera's manual for how it behaves. A focus lead setting stays
    possible later if users ask.

## 11. Not in version 1

- Bluetooth straight to a camera (Sony, Canon, Nikon protocols). Per brand, and nothing here to
  test it with.
- The parked head macro (milestone 7).
- Making the video on the printer. The pictures stay on the camera's card; the video tool
  (`video-tool/`, open 8) makes it on the user's computer.
- Anything on the printer's 4-pin or 6-pin ports.
- The web request output (the second story, milestone 8).
- The camera on USB output (the third story, milestone 10).
