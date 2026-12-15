<!-- For a release pull request, keep the checklist and tick it. For any other change, delete it. -->

## What changes

## Release checklist (a release brings its docs)

- [ ] Each package bumped: its `manifest.json` version, and its `doc/CHANGELOG.md` entry saying what changed for the user and why
- [ ] **The store's description** (`plugin/manifest.json`, `description`) says what is new; the gate checks that it names every way the plugin fires
- [ ] **README.md**: what it does says what is new; the version table matches (the gate checks the table)
- [ ] **GUIDE.md**: what is new is in its section (what you need, how to set it up, how to check it, what its misses mean); the gate checks that every way of firing is named
- [ ] The plugin's own page guides (`page_guide_*`), if the setup or a miss changed
- [ ] `DESIGN.md`: the section the change makes true, with what was measured, read or proposed
- [ ] Video tool, if it changed: `VERSION`, its footer and `CHANGELOG.md`; after the merge, mauker.com.br's copy refreshed from the repo
- [ ] Tested on a printer: which printer, what was tried
- [ ] After the merge: the main-index fork synced, one tag per package on the merge commit, the store pull request read before merging
