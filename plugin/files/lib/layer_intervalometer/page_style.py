# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page's look: Bespok3d's palette, light and dark, and the two layouts of mockup D.

A wide screen gets the cards on a twelve-column grid, the control panel of mockup A. A narrow
one gets one column in the order of mockup B: the test shot as a large round button, then the
"Next step" card when there is one, the plan and the print, with the rest folded below (the
folds are `details.fold`, opened by the page script on a wide screen; the guides stay folded on
both). The "Next step" card is hidden when all is well, and the plan card beside it takes the row.
System fonts only and nothing fetched: the printer serves this page offline. The guides'
drawings (0.6.2) take their colours from the same palette through the `gd-` classes.
"""

from __future__ import annotations

PAGE_STYLE = """:root {
  color-scheme: light dark;
  --bg: oklch(96.5% 0.008 180); --bg-elev: oklch(99% 0.004 180);
  --bg-sunken: oklch(93.5% 0.012 180);
  --ink: oklch(22% 0.02 220); --ink-2: oklch(38% 0.018 220); --ink-3: oklch(54% 0.015 220);
  --line: oklch(89% 0.012 200); --line-strong: oklch(80% 0.018 200);
  --accent: oklch(52% 0.1 195); --accent-fg: oklch(99% 0.005 180);
  --accent-soft: oklch(52% 0.1 195 / 0.18); --accent-tint: oklch(94% 0.025 195);
  --ok: oklch(50% 0.13 155); --ok-bg: oklch(95% 0.04 155);
  --warn: oklch(55% 0.14 65); --warn-bg: oklch(96% 0.05 80);
  --shadow: 0 1px 2px oklch(30% 0.02 60 / 0.06), 0 2px 8px oklch(30% 0.02 60 / 0.05);
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: oklch(20% 0.012 215); --bg-elev: oklch(24.5% 0.014 215);
    --bg-sunken: oklch(17% 0.012 215);
    --ink: oklch(96% 0.006 180); --ink-2: oklch(82% 0.01 200); --ink-3: oklch(64% 0.014 210);
    --line: oklch(32% 0.014 210); --line-strong: oklch(42% 0.018 205);
    --accent: oklch(74% 0.11 195); --accent-fg: oklch(16% 0.02 215);
    --accent-soft: oklch(74% 0.11 195 / 0.24); --accent-tint: oklch(30% 0.05 195);
    --ok: oklch(78% 0.14 155); --ok-bg: oklch(29% 0.06 155);
    --warn: oklch(80% 0.13 75); --warn-bg: oklch(29% 0.06 75);
    --shadow: 0 1px 2px oklch(0% 0 0 / 0.3), 0 4px 14px oklch(0% 0 0 / 0.25);
  }
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body { margin: 0 auto; max-width: 1180px; padding: 16px 16px 40px; background: var(--bg);
  color: var(--ink); font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
h1 { font-size: 20px; margin: 0; } h2 { font-size: 15px; margin: 0; } h3 { font-size: 14px; }
p { margin: 0; }
input, select, button { font: inherit; color: inherit; }
input[type="number"], select { padding: 5px 8px; border: 1px solid var(--line-strong);
  border-radius: 6px; background: var(--bg); }
input[type="number"] { width: 5.5em; }
input[type="text"] { width: min(28em, 100%); padding: 5px 8px; border: 1px solid var(--line-strong);
  border-radius: 6px; background: var(--bg); }
a.btn { display: inline-block; color: var(--ink); text-decoration: none; }
.link-button { padding: 0; border: 0; background: none; color: var(--accent); cursor: pointer;
  font-size: 13px; font-weight: 600; text-decoration: underline; }
.webcam-source { display: flex; flex-direction: column; gap: 8px; }
.rows li .buttons { margin-top: 8px; }
a { color: var(--accent); }
.hint { font-size: 13px; color: var(--ink-3); }
.chip { font: 12px ui-monospace, Menlo, monospace; padding: 2px 8px; border-radius: 999px;
  border: 1px solid var(--line); }
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px;
  border-radius: 999px; font-size: 13px; font-weight: 600; }
.pill::before { content: ""; width: 8px; height: 8px; border-radius: 50%;
  background: currentColor; }
.pill.ok { color: var(--ok); background: var(--ok-bg); }
.pill.warn { color: var(--warn); background: var(--warn-bg); }
.pill.idle { color: var(--ink-3); background: var(--bg-sunken); }
.btn { padding: 8px 14px; border-radius: 10px; border: 1px solid var(--line-strong);
  background: var(--bg-elev); font-weight: 600; cursor: pointer; }
.btn.primary { background: var(--accent); color: var(--accent-fg); border-color: var(--accent); }
.btn:disabled { opacity: 0.5; cursor: default; }
.switch { display: inline-flex; align-items: center; gap: 10px; font-weight: 600; cursor: pointer; }
.switch input { position: absolute; opacity: 0; width: 1px; height: 1px; }
.switch .track { width: 44px; height: 26px; border-radius: 999px; background: var(--line-strong);
  position: relative; flex: none; }
.switch .track::after { content: ""; position: absolute; top: 3px; left: 3px; width: 20px;
  height: 20px; border-radius: 50%; background: white; transition: transform 0.15s; }
.switch input:checked + .track { background: var(--accent); }
.switch input:checked + .track::after { transform: translateX(18px); }
.switch input:focus-visible + .track { outline: 3px solid var(--accent-soft); }
.top, .card { background: var(--bg-elev); border: 1px solid var(--line); border-radius: 14px;
  padding: 16px; box-shadow: var(--shadow); }
.top { display: grid; gap: 8px 16px; grid-template-columns: 1fr auto; align-items: center;
  margin-bottom: 16px; }
.title-row, .actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.top > p { grid-column: 1 / -1; }
.state-line { font-size: 16px; font-weight: 600; }
.cards { display: flex; flex-direction: column; gap: 16px; }
.card { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
details.card { display: block; }
details.card > * + * { margin-top: 10px; }
.card > summary { cursor: pointer; list-style: none; display: flex; align-items: center;
  justify-content: space-between; gap: 10px; }
.card > summary::-webkit-details-marker { display: none; }
.buttons { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
.unsaved { color: var(--warn); font-weight: 600; }
.steps { margin: 0; padding-left: 22px; display: flex; flex-direction: column; gap: 8px; }
.steps ul { margin: 6px 0 0; padding-left: 18px; }
.links { display: flex; flex-wrap: wrap; gap: 6px 16px; font-weight: 600; }
.next { border-color: var(--accent); }
.guide-section { border-top: 1px solid var(--line); padding-top: 10px; }
.guide-section > summary { cursor: pointer; font-weight: 600; }
.guide-section > ul, .guide-section > ol, .guide-section > p, .guide-section > div {
  margin-top: 8px; }
.guide-section ul { display: flex; flex-direction: column; gap: 6px; padding-left: 20px; }
.guide-section > h3 { margin: 12px 0 4px; font-size: 13px; color: var(--ink-3); }
.guide-drawing { margin: 10px 0 4px; }
.guide-drawing svg { display: block; width: 100%; max-width: 360px; height: auto; }
.guide-drawing figcaption { margin-top: 4px; max-width: 360px; }
.gd-part { fill: var(--bg-sunken); stroke: var(--ink-3); }
.gd-ours { fill: var(--accent-tint); stroke: var(--accent); }
.gd-optional { fill: none; stroke: var(--ink-3); stroke-dasharray: 5 4; }
.gd-empty { fill: none; stroke: var(--line-strong); }
.gd-end { fill: var(--warn-bg); stroke: var(--warn); }
.gd-line, .gd-leader { fill: none; stroke: var(--ink-3); }
.gd-leader { stroke-dasharray: 2 3; }
.gd-cable { fill: none; stroke: var(--ink-2); stroke-width: 2; }
.gd-arm { fill: var(--bg-elev); stroke: var(--ink-2); }
.gd-hole { fill: var(--ink-2); }
.gd-signal { fill: none; stroke: var(--warn); stroke-dasharray: 4 3; }
.gd-signal-fill { fill: var(--warn); }
.gd-wave { fill: none; stroke: var(--accent); stroke-width: 1.5; }
.gd-docks { fill: var(--line-strong); } .gd-print { fill: var(--ink-3); }
.gd-spot { fill: var(--accent); }
.gd-text { fill: var(--ink-2); font-size: 12px; }
code { font: 12px ui-monospace, Menlo, monospace; background: var(--bg-sunken); padding: 1px 4px;
  border-radius: 4px; }
.fold > summary::after, .guide > summary::after { content: "\\203A"; color: var(--ink-3);
  font-size: 20px; }
.progress { height: 8px; background: var(--bg-sunken); border-radius: 999px; overflow: hidden; }
.progress > span { display: block; height: 100%; width: 0; background: var(--accent); }
.stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.stat { background: var(--bg-sunken); border-radius: 10px; padding: 8px 10px; }
.stat b { display: block; font-size: 20px; font-variant-numeric: tabular-nums; }
.stat span { font-size: 12px; color: var(--ink-3); }
.notice { padding: 10px 12px; border-left: 4px solid var(--warn); background: var(--warn-bg);
  border-radius: 0 10px 10px 0; font-size: 14px; }
.sentence { font-size: 16px; }
.rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
.rows li { padding: 8px 10px; border: 1px solid var(--line); border-radius: 10px; font-size: 14px; }
.tallies { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.tally { padding: 2px 9px; border-radius: 8px; font-size: 12px; }
.tally.ok { color: var(--ok); background: var(--ok-bg); }
.tally.warn { color: var(--warn); background: var(--warn-bg); }
.trace { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0 0;
  font: 12px ui-monospace, Menlo, monospace; }
.outputs-part { display: flex; flex-direction: column; gap: 16px; margin-top: 6px;
  padding-top: 16px; border-top: 1px solid var(--line); }
.outputs-part .more[open] { gap: 12px; }
.more > summary .hint { margin-left: 8px; font-weight: 400; }
.codes li { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; padding: 10px 12px;
  cursor: grab; }
.codes li.dragging { opacity: 0.5; }
.codes input[type="number"] { width: 3.5em; }
.switch-rows { display: flex; flex-wrap: wrap; gap: 10px 24px; }
.switch-rows label, .codes label { display: inline-flex; align-items: center; gap: 8px; }
.switch-rows label.lacking { color: var(--ink-3); }
.switch-group { display: contents; }
.checks { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column;
  gap: 8px; }
.checks li { display: grid; grid-template-columns: 22px 1fr; gap: 10px; font-size: 14px; }
.tick { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center;
  font-size: 13px; font-weight: 700; }
.tick.ok { background: var(--ok-bg); color: var(--ok); }
.tick.todo { background: var(--warn-bg); color: var(--warn); }
.tick.ask { background: var(--bg-sunken); color: var(--ink-3);
  border: 1px dashed var(--line-strong); }
.picture-row { display: flex; flex-wrap: wrap; gap: 12px 16px; align-items: flex-start;
  padding-top: 12px; border-top: 1px solid var(--line); }
.picture-side { flex: 1 1 220px; display: flex; flex-direction: column; gap: 8px; }
.thumbnail { width: 240px; max-width: 100%; height: auto; image-rendering: auto;
  border-radius: 8px; border: 1px solid var(--line); }
.device-rows { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 0 12px; }
.device-row { grid-column: 1 / -1; display: grid; grid-template-columns: subgrid;
  align-items: start; padding: 10px 0; border-top: 1px solid var(--line); }
.device-row:first-child { border-top: 0; padding-top: 0; }
.device-row > .pill { justify-self: start; }
.device-row > div { display: flex; flex-direction: column; gap: 4px; }
.points { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 4px; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.picture-grid { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
.picture-grid img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: contain;
  background: var(--bg-sunken); border: 1px solid var(--line); border-radius: 8px; }
.picture-grid span { display: block; margin-top: 4px; font-size: 12px; color: var(--ink-3); }
.whole-picture { display: block; max-width: 100%; max-height: 75vh; width: auto; height: auto;
  border-radius: 8px; border: 1px solid var(--line); }
.more > summary { cursor: pointer; font-weight: 600; color: var(--ink-2); }
.more[open] { display: flex; flex-direction: column; gap: 8px; }
@media (min-width: 760px) {
  .cards { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); }
  .now, .plan { grid-column: span 7; } .box, .next { grid-column: span 5; }
  .cards:has(> .next[hidden]) > .plan { grid-column: span 12; }
  .guide { grid-column: span 12; }
  .prints { grid-column: span 8; } .timer { grid-column: span 4; }
  .whole { grid-column: span 12; }
  .help { grid-column: span 12; }
  .fold > summary { cursor: default; } .fold > summary::after { content: ""; }
  .box > summary .pill { display: none; }
}
@media (max-width: 759px) {
  .top { grid-template-columns: 1fr; justify-items: center; text-align: center; }
  .title-row { justify-content: center; }
  .actions { flex-direction: column-reverse; gap: 14px; }
  .shutter { width: 128px; height: 128px; border-radius: 50%; font-size: 16px;
    border: 6px solid var(--accent-soft); box-shadow: 0 6px 24px var(--accent-soft); }
  .next { order: 1; } .plan { order: 2; } .now { order: 3; } .timer { order: 4; }
  .whole { order: 4; } .prints { order: 5; } .box { order: 6; } .guide { order: 7; }
  .device-rows, .device-row { grid-template-columns: minmax(0, 1fr); row-gap: 6px; }
  .help { order: 8; }
}
"""
