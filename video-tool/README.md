# The video tool

A web page that turns the pictures from a print into a timelapse video, in the visitor's own
browser. Nothing is uploaded: the page's Content-Security-Policy forbids it any connection
(`connect-src 'none'`), so the promise is kept by the browser, not only by this code.

It encodes with the browser's own H.264 encoder (WebCodecs) and writes the MP4 itself
(`mp4_file.mjs`), so it needs no library, no build step and no server of its own. Published to this
repository's GitHub Pages site by `.github/workflows/pages.yml`.

It has a version of its own, apart from the plugin's, in `VERSION` and the page's footer; each
one has an entry in `CHANGELOG.md`, and a test holds the three together. A change to the page
bumps it and writes its entry in the same change.

## What it does

- Takes pictures handed over by a printer's page (since 1.1.0, `printer_handoff.mjs`): the
  plugin's Make the video opens this page in a new tab and sends one folder of webcam pictures
  across, tab to tab, with nothing uploaded. Only from the tab that opened it, JPEG only, and in
  the order start, pictures, end; anything else ends it with its reason.
- Takes the pictures chosen, a folder or dropped files, and puts them in the order they were taken
  (file names with the numbers read as numbers). HEIC, raw files it does not read (DNG, for one),
  and anything else it cannot open are set aside and named, one line per kind.
- Reads raw files from Nikon (NEF), Canon (CR2, and CR3 through `cr3_preview.mjs`), Olympus and
  OM System (ORF) and Sony (ARW), through the JPEG the camera keeps inside each one
  (`raw_preview.mjs`), turned as the camera was held. It is the camera's own rendering, not a
  development of the raw data. With RAW + JPEG, a shot's raw file is set aside and its JPEG used,
  so one shot is one frame. An ORF or a CR3 is looked inside when it is chosen, and one laid out in
  a way the page has not seen is set aside with its reason; an Olympus high-resolution shot's ORI
  is set aside, its ORF used.
- Makes an H.264 MP4 at 1080p or up to 4K, at the chosen frames a second, and can hold the last
  picture (the parked end frame) on screen for a few seconds at the end, at the same frame rate.
- Fits a picture of another shape than the first whole, with black bars, and says which.
- Stops, naming the file, on a picture it cannot open: a gap in a timelapse is to be seen, not
  smoothed over.

"4K" of a camera's 3:2 picture is 3744 x 2496: 3840 x 2560 is past the largest frame H.264 levels
5.1 and 5.2 allow, and Chrome's encoder refuses level 6.0 (`video_plan.mjs`).

## Layout

```text
index.html          the page
video-tool.css      its look, the plugin page's palette
page.mjs            connects the modules below to the page
frame_encoding.mjs  the pictures through WebCodecs into encoded samples (browser only)
mp4_file.mjs        the encoded samples into an MP4 file
video_plan.mjs      size, frame count, bitrate and H.264 level, worked out before encoding
shooting_order.mjs  which files are pictures, in the order they were taken
printer_handoff.mjs the pictures a printer's page hands over from the tab that opened this one
raw_preview.mjs     the JPEG inside a raw file (NEF, CR2, ORF, ARW; CR3 by the module below)
cr3_preview.mjs     the JPEG inside a Canon CR3, an ISO media file like an MP4
plan_wording.mjs    the sentences the page shows
kofi-button.svg     Ko-fi's own button, a copy kept here so the page fetches nothing from elsewhere
VERSION             the tool's version, shown in the footer (CHANGELOG.md has each one)
CHANGELOG.md        what each version changed for someone making a video
tests/              node --test, no browser needed
```

## Where it can run

Browsers make videos (WebCodecs) only on an `https` page or on the computer's own (`localhost`).
So the tool is published on its own site, and it is not served from the printer: there the page
would be plain `http` on a local address and have no encoder (measured in Chrome, 2026-12-05).
Opened that way, it says so and gives the published address.

## Run it on your own machine

The page loads JavaScript modules, which browsers will not do from a `file://` address, so serve
the folder, from the repository's root:

```sh
python3 -m http.server 8000 -d video-tool
```

Then open <http://localhost:8000>. A local address counts as secure, so WebCodecs is available.

## Tests

```sh
node --test video-tool/tests/*.test.mjs
```

They cover everything but `frame_encoding.mjs` and `page.mjs`, which need a browser's encoder. Those
were checked in Chrome on 2026-12-05 against a pretend card (60 pictures at the D3100's 4608 x 3072,
a portrait one, raw files, a broken JPEG): ffmpeg decoded the made MP4 clean, at the frame count,
size and level planned, and the broken file stopped the video with its name. It also works in
Chrome and Safari on a Mac, at 1080p and at 4K (the maintainer, 2026-12-05). Not yet tried in
Firefox.

Nikon raw, 2026-12-07: all 31 NEFs of a D7000 card (4992 x 3280, big-endian) gave a whole JPEG of
4928 x 3264 each, about 11 ms a file in node; six of them through the page in headless Chrome made a
1080p H.264 MP4 of six frames that ffmpeg decoded clean, with no console errors. All 31 were shot
upright; the turned case is checked by its test and by writing orientation 6 into one of those
JPEGs, which PIL then showed 3264 x 4928. Not yet tried: a D3100's NEF, a portrait NEF from a
camera, Safari.

Canon raw, 2026-12-11: all 134 CR2s of a Canon EOS 1000D cone print (3888 x 2592, little-endian)
gave the JPEG of the first directory, 1936 x 1288 each: half size, as this camera stores it, and
the same picture as the camera's own JPEG of the shot. Before, the page would have taken the
160 x 120 thumbnail, the only JPEG a CR2 marks the way a NEF does. The 31 D7000 NEFs gave the
same 4928 x 3264 JPEGs as before. Six of the CR2s through the page in headless Chrome made a
1920 x 1276 H.264 MP4 of 96 frames that ffmpeg decoded clean, with no console errors. Newer Canon
bodies keep a full-size JPEG there (5472 x 3648 in a 7D Mark II's, as reported); not tried here.

Olympus raw, 2026-12-11: one ORF from an E-M10 Mark IV (5200 x 3904, "IIRO") gave the 3200 x 2400
JPEG its maker note points to, the same bytes as taken out by hand; through the page in headless
Chrome it made an MP4 ffmpeg decoded clean. A copy with the maker note's "OLYMPUS" mark spoiled was
set aside when chosen, with its reason, and the video made from the other. Only that one camera's
layout is read; other Olympus and OM System bodies are not tried. The sample is kept outside the
repository, with the maintainer.

Raw files of 27 bodies, 2026-12-11 (97 files from raw.pixls.us and his friends, kept with the
maintainer, outside the repository): every one gave a baseline JPEG.

| Format | Bodies | JPEG inside |
| --- | --- | --- |
| CR3 | EOS M50, R, 90D, PowerShot G7 X Mark III, R5, R6, R6 Mark II, R6 Mark III; RAW and C-RAW, crop and dual pixel | full size, 3408 x 2272 (R6 crop) to 8192 x 5464 (R5) |
| CR2 | EOS 7D Mark II (and the 1000D above) | 5472 x 3648, full size |
| NEF | D3100, D90, D850, Z 7, Z 9 (High Efficiency raw too) | full size, to 8256 x 5504; the M and S raw sizes give their own size |
| ORF | E-500, E-3, E-420, E-M5 Mark III, E-M10 Mark IV, OM-5, OM-1 (high-resolution shots and ORIs too) | 1600 x 1200 on the E-series, 3200 x 2400 from the OM-D on |
| ARW | DSLR-A700, RX100, A6300, A7 III, A7 IV, A1 | 1616 x 1080 on the older bodies; full size on the A7 IV and A1 |

So an older Sony makes a video 1616 wide, not 1920: the page never enlarges a picture. Olympus's
maker note came three ways (`raw_preview.mjs`), all read; before, the E-500's ORF gave its
160 x 120 thumbnail and the OM System bodies' were refused. Through the page in headless Chrome:
two R6 CR3s, two RX100 ARWs, and an E-500 ORF with an OM-5 ORF and ORI (the ORI set aside) each
made an MP4 ffmpeg decoded clean. Not tried: a raw burst CR3, which is set aside if its first
track is not the JPEG.
