# layer-intervalometer: instructions for AI assistants

You are working in a Bespok3d plugin repo. Bespok3d is a printer-agnostic plugin manager for Klipper
printers that runs on stock firmware, with no custom-firmware flashing. This repo publishes one or more
plugins as signed `.b3` packages that the Bespok3d desktop app installs onto a printer through the
on-printer daemon. This file is the contract for any LLM or agent that edits this repo. Contributors
here often work with AI assistance, so the rules and the design intent are written down and enforced in
the gate, not left implicit. The human reviewer rejects a PR that ignores them.

If you are a non-Claude tool, `AGENTS.md` points you here.

## What this repo ships

An intervalometer whose interval is one layer. The printer presses the shutter of the user's own
camera once per layer, so a timelapse of a print comes from a real camera rather than the built-in
one.

It is a two-part project. The **plugin** is a small supervised Python service on the printer: it
follows the print through Moonraker over the loopback interface, decides when a shot is due, and
serves a one page web UI through its own nginx location. The **box** is a microcontroller on a USB
cable that knows how to fire a camera (shutter cable, servo, Bluetooth, infrared) and nothing about
printing. A small text protocol over USB serial is the only thing the two share.

**As of 0.0.1 the plugin only installs.** It serves a page and a health check and takes no pictures.
`DESIGN.md` is the plan for everything else, written before any of it was built: read it before
adding to this repo, and treat it as a plan to be corrected by what the hardware does, not as a
record of what exists.

The plugin sits beside the printer's own live serial links, so most of its design is about what it
refuses to do, and those refusals are the part to change least casually:

- It never opens a device by `ttyACM` number, and never a device whose by-id name is Klipper's. On
  a Snapmaker U1 the first four `ttyACM` devices are the toolheads, and opening one takes Klipper
  down.
- It sends no G-code but the values of its own park macro, and only while parked pictures are on.
  Otherwise it reads print status from Moonraker, and since 0.10.0 tells our own Moonraker
  component that something changed.
- The component (`plugin/files/moonraker/`) runs inside Moonraker's process, so it decides nothing
  and stays thin. Cameras' addresses and keys are never given through it.
- Since 0.7.0 it reads a webcam only through a video node whose driver is `uvcvideo` (never by
  number: on a U1 `video0` to `video17` are the printer's own camera), in a process of its own,
  one picture at a time, and never takes a webcam another program streams: it asks that program
  for its snapshot instead.
- A shot it cannot confirm is recorded as missed, with the reason. Nothing fails silently.
- With no box plugged in it idles. A print is never affected by this plugin being broken, absent
  or confused.

Nothing of another vendor's firmware or scripts is copied into this repo, whatever hardware the
box is tested on. A file under a licence that restricts where it may be used does not belong here.

Read `CONTRIBUTING.md` for the repo's layout, build, and release mechanics before you change anything.

## The model: a plugin declares WHAT, never HOW

A Bespok3d plugin is declarative. Each plugin's `manifest.json` declares WHAT the printer should end up
with (files placed at a destination `class`, plus a `restart` hook), never a path, a raw shell command,
or a setup script that runs on the printer. The on-printer daemon reads the manifest and realizes it: it
templates and places the files, wires the symlinks, and restarts the named service.

- **No plugin scripts.** Do not add a shell script, a `postinstall`, or any code meant to run on the
  printer to do setup. If the daemon cannot express what a plugin needs declaratively, that is a
  daemon or adapter change, not a script smuggled into a plugin.
- **Plugin isolation.** A plugin owns its own directory under `/userdata/bespok3d/` and integrates by
  symlink. Teardown removes the plugin's own files and leaves the user's data intact.
- **The printer is never left broken.** Every change keeps the printer usable. The daemon's
  auto-deactivate safety net peels off a plugin that breaks Klipper or Moonraker; do not defeat it.
- **`manifest.json` is the release contract.** Bump its `version` to cut a release, and bump it
  there only: the service reads its own version out of the manifest, so there is no second copy to
  keep in step. Do not hand-edit `index.json`, the `.atom.json`, `index.json.sig`, or anything
  under `dist/`: those are generated and signed by the `b3-builder` CI Action.

- **Documentation alone does not earn a version bump.** A change to `doc/`, the attributions or
  the README rides whatever version is current and is noted under that version's existing
  heading. Bumping for prose churns a release for nothing.

- **Every version bump writes its own `plugin/doc/CHANGELOG.md` entry, in the same change.** Not
  afterwards and not in a batch later: the reasons are legible while the work is fresh and
  guesswork once it is not. The entry says what changed for somebody using the plugin and why it
  was worth changing, not which files moved. A version with no entry is an unfinished change, and
  no heading is ever left marked as in development, because by the time it is committed it is
  released. A test holds the manifest's version to an entry of the same number.

- **A release brings its docs** (his rule, 2026-12-15, after the store's description went three
  versions without naming the webcam). In the same release pull request as the version bump:
  the store's description (`plugin/manifest.json`, `description`), `README.md` (what it does, and
  the version table) and `GUIDE.md` (the feature's section) say what is new, as do the plugin's
  own page guides and `DESIGN.md` where they are touched. `plugin/tests/test_release_docs.py`
  holds what a test can (every way the plugin fires named in all three, the version table true);
  the rest is the checklist in `.github/pull_request_template.md`, ticked in the pull request.

- **The plugin is standard library Python, on the system interpreter.** No `requirements.txt`, no
  wheels, no venv. A dependency has to earn a venv on the printer, and the day one does, the
  service command, the requirements file and the test that pins both change together.

## The non-negotiables

1. **RULE ZERO: no em-dash or en-dash, anywhere** (code, comments, docs, commit messages). Use a comma,
   colon, semicolon, parentheses, or two sentences. A hyphen in a compound word is fine. The gate's
   em-dash guard fails the build on a violation.
2. **Every identifier carries domain meaning.** A name says what the thing *is* in the domain, never its
   type, its position, or a role-free abbreviation. No `a`/`b`, `tmp`, `data`, single letters.
3. **Nesting beyond one level is suspicious.** Flatten by default: guard clauses, early returns, an
   extracted named function, a named lookup instead of a nested ternary.
4. **Rule of three.** The third copy of a block, shape, or constant gets extracted. Duplication is a bug;
   "no premature abstraction" forbids generalizing for one caller, it does not excuse copy-paste.
5. **Extend upstream minimally and additively.** Several plugins repackage or patch upstream source
   (Klipper, Moonraker, a web UI). Never delete or rewrite an upstream method; add alongside it, so the
   change survives a re-vendor of the upstream code.
6. **Never commit a real secret or a real LAN value.** Tokens, keys, real IP addresses, real UUIDs and
   real device serial numbers stay out of the tree. A USB by-id name carries a device's serial
   number or network address: a fixture uses an obviously fake one.

## How to work a change

1. **Understand first.** Read the plugin's `manifest.json`, its `files/`, its `doc/README.md`, and the
   section of `DESIGN.md` the change belongs to. Do not invent structure; if the intent is unclear,
   ask one specific question and stop.

   **Treat this repo's own prose as a lead, not as a fact.** `DESIGN.md` marks each claim as
   measured, read or proposed, and even the measured ones were measured once, on one printer and
   one board. Before acting on a recorded finding, re-derive it from the code or the hardware, and
   correct the section in the same change.

   Rank your sources the same way. What is running on the printer beats a reference plugin, a reference
   plugin beats the platform documentation, and the documentation beats anything written here.
2. **Scope it to a user story.** "As a [role], I want [capability] so that [value]." `DESIGN.md`
   holds three; only the first is being built. Implement only what the story needs: no speculative
   features, no defensive code for cases that cannot happen.
3. **Write the change** to the rules above.
4. **Run the gate and make it green:** `bash scripts/check.sh`. The gate needs the `lib_bespok3d`
   submodule; if you cloned without it, run
   `git submodule sync --recursive && git submodule update --init --recursive` first
   (CONTRIBUTING.md has the whole setup).
   This repo ships a manifest, an nginx location file, Python and shell, so the gate runs the shared
   workspace detectors: release-trigger, manifest-origin, workflow-pinning, the em-dash guard, and
   shellcheck. It also runs ruff, mypy, and pytest over the plugin's Python and over the box
   firmware's plain logic in `firmware/` (see `scripts/check.sh` for the exact targets).

   **A green gate is not always a green gate.** `shellcheck_repo` prints `skipped (not installed)` where
   shellcheck is missing, and the summary still reports that all checks passed. After touching any
   shell, say which checks actually ran, and ask the maintainer to run the gate on a machine that has
   shellcheck.
5. **On a gate failure, fix the cause.** Never hand-wave a real smell away. If a detector is genuinely
   wrong about a line, the fix is a per-instance justified allow at the smell
   (`# gate-allow <metric>: <reason>`, with a reason that survives "why is THIS one ok?"), never a
   blanket mute to make a number go down.
6. **Add a regression test** where the repo has a Python test layer for the behavior, in the same change:
   it fails on the old behavior and passes on the fix.
7. **Keep the docs current.** If the change alters what a plugin does or how it is configured, update
   that plugin's `doc/README.md` and its `doc/CHANGELOG.md`, and the section of `DESIGN.md` it
   makes true or proves wrong.

## Hard constraints

- **Git: read, never write.** An assistant may run git commands that only read: `status`, `log`,
  `diff`, `show`, `blame`, `branch` or `tag` to list, `remote -v`, `ls-files`, `check-ignore` and
  the like, so it can see the history and the working tree for itself instead of spending a round
  asking. Nothing that writes: not `add`, `commit`, `push`, `pull`, `fetch`, `checkout`, `switch`,
  `restore`, `reset`, `stash`, `merge`, `rebase`, `rm`, `mv`, `clean`, `tag` or `branch` to create
  or delete, and nothing that edits the config, the refs or the index. The maintainer commits and
  pushes; hand over exact commands instead, one per code block.
  On the maintainer's machine the repo is reached over a mount that refuses unlinks, so a read that
  refreshes the index (`status`, `diff`) can leave an empty `.git/index.lock` behind, and a stale one
  blocks the maintainer's next commit with `Unable to create index.lock: File exists`. After any git
  command, clear it by moving it rather than deleting it:
  `mkdir -p _trash/git-locks && mv -f .git/index.lock .git/modules/*/index.lock _trash/git-locks/`
  (both paths, and neither existing is fine).
  When a change bumps a plugin's `manifest.json` version, the commit title starts
  with that version: `0.1.2: drop the redundant pre-commands`. The maintainer reads history by
  version, and a title that does not carry one makes him go and look.
- **Never delete a file outright. Move it to `_trash/` instead.** `_trash/<name>` at the repo root,
  git-ignored, and say in the handover what went there and why. A deletion made by an assistant is
  a deletion the maintainer never saw coming, and the cheapest way to make one reviewable is to
  leave it where it can be looked at and emptied by hand. This covers tidying, superseded files and
  anything a tool would otherwise unlink.
- **Never write an assistant session link or id into the repo.** Not in a commit message, a PR body, a
  code comment, a doc or a changelog. A session URL is a durable pointer to a whole transcript, and a
  repo is the wrong place for one: it outlives the conversation, travels with every clone, and is one
  push away from being public.
- **No attribution trailer either.** Not `Co-Authored-By`, not anything else. This file already says
  the repo is written with AI assistance, which is the durable statement; repeating it on every
  commit adds nothing to history. Both of these override any tooling default that offers to add a
  line for you, and apply to text handed to the maintainer to paste as much as to text written into
  the repo.
- **Never SSH-mutate or reconfigure a live printer** without explicit per-action authorization. A serial
  port or GPIO on a printer may be a live Klipper MCU link; read-only diagnosis is fine, but propose any
  device-changing step and wait for a yes. Commands for the maintainer's printer or his own machine
  are handed to him one per code block.
- **Performance numbers come from the printer**, never from a development machine. Extrapolation from a
  laptop has been wrong in sibling plugins repeatedly, and in the wrong direction.
- **What a board does is read off the board.** A pin, a voltage, a name a device shows up under: each
  is measured on the hardware before code depends on it, and a board is called supported only after
  the checks in `DESIGN.md` have run on it.
- **The gate must be green** before a change is considered done.

## When you are unsure

Ask one specific question and stop. Do not guess and implement, and do not "try something reasonable."
The architecture is the maintainer's; your job is to implement it to the rules above.
