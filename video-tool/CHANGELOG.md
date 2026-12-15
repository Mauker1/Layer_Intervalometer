<!--
SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
SPDX-License-Identifier: AGPL-3.0-or-later
-->

# Changelog

The video tool's own versions, apart from the plugin's: the page is published on its own, to
mauker.com.br and this repository's GitHub Pages site, whenever it changes. The number is in
`VERSION` and in the page's footer, and a test holds the three to one another.

## 1.1.0

**Pictures straight from the printer.** The Layer Intervalometer page on a printer (plugin 0.7.3
and later) has a Make the video button beside each folder of webcam pictures. It opens this page
in a new tab and hands the folder over, from that tab to this one, so there is no zip to download
and unpack first. Nothing is uploaded on the way: the pictures go from one tab of your browser to
the other, and this page still opens no connection of its own. It takes pictures only from the tab
that opened it, JPEG only, and if anything arrives out of order or is not a picture it says so and
makes nothing from it. Choosing or dropping pictures works as before.

## 1.0.0

**The first numbered version**, of the page as it has been used since the first prints: it turns
the pictures from a print into an H.264 MP4 in your own browser, with nothing uploaded (the page
may not open any connection at all). It takes a folder or dropped files and puts them in the order
they were taken; reads JPEG and the picture kept inside raw files from Canon (CR2, CR3), Nikon
(NEF), Olympus and OM System (ORF) and Sony (ARW); makes 1080p up to 4K at the frame rate chosen;
can hold the last, parked picture for a few seconds at the end; and stops on a picture it cannot
open, naming the file, rather than leaving a gap. The footer now says which version you are using,
so a report can name it.
