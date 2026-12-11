// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
//
// Which of the chosen files are pictures, and in what order they were taken.
//
// A camera numbers its pictures as it takes them (DSC_0009.JPG, DSC_0010.JPG), so the order is the
// file names' order with the numbers read as numbers: DSC_0010 after DSC_0009, and IMG_10 after
// IMG_9 for a phone that does not pad. A file that is not a picture the browser can open is set
// aside and named, never dropped without a word.
//
// A Nikon or Canon raw file (NEF, CR2) is a picture too: raw_preview.mjs opens the JPEG the camera
// keeps inside it. A camera set to RAW + JPEG writes both for every shot, DSC_0010.NEF beside
// DSC_0010.JPG, and one shot is one frame: the JPEG is used and the raw file is set aside.

const RAW_EXTENSIONS = new Set(['nef', 'cr2'])
const PICTURE_EXTENSIONS = new Set(['jpg', 'jpeg', 'png', 'webp', ...RAW_EXTENSIONS])
const JPEG_EXTENSIONS = new Set(['jpg', 'jpeg'])
const RAW_BESIDE_ITS_JPEG = 'a raw file beside its JPEG: the JPEG is used.'

// Pictures a browser cannot open, named so the page can say what to do rather than just "skipped".
const UNREADABLE_PICTURE_ADVICE = new Map([
  ['heic', 'HEIC (an iPhone picture): set the camera to "Most Compatible" for JPEG, or convert them first.'],
  ['heif', 'HEIF: convert them to JPEG first.'],
  ['cr3', 'a newer Canon raw file (CR3): shoot JPEG, or export JPEGs from the raw files first.'],
  ['dng', 'a raw file: export JPEGs from the raw files first.'],
])

const shootingNumberOrder = new Intl.Collator('en', { numeric: true, sensitivity: 'base' })

/**
 * @template {{ name: string }} PictureFile
 * @param {PictureFile[]} chosenFiles
 * @returns {{ pictures: PictureFile[], setAside: { name: string, reason: string }[] }}
 */
export function picturesInShootingOrder(chosenFiles) {
  const shotsWithJpeg = new Set(chosenFiles.filter((file) => isJpeg(file.name)).map((file) => shotName(file.name)))
  const isRawBesideItsJpeg = (file) => isRawWithJpegInside(file.name) && shotsWithJpeg.has(shotName(file.name))
  const pictures = chosenFiles
    .filter((file) => PICTURE_EXTENSIONS.has(extensionOf(file.name)) && !isRawBesideItsJpeg(file))
    .sort((earlier, later) => shootingNumberOrder.compare(earlier.name, later.name))
  const rawBesideJpeg = chosenFiles
    .filter(isRawBesideItsJpeg)
    .map((file) => ({ name: file.name, reason: RAW_BESIDE_ITS_JPEG }))
  const notPictures = chosenFiles
    .filter((file) => !PICTURE_EXTENSIONS.has(extensionOf(file.name)))
    .filter((file) => !isCameraBookkeeping(file.name))
    .map((file) => ({ name: file.name, reason: reasonSetAside(file.name) }))

  return { pictures, setAside: [...rawBesideJpeg, ...notPictures] }
}

/** A Nikon or Canon raw file, whose picture is the JPEG inside it (raw_preview.mjs). */
export function isRawWithJpegInside(fileName) {
  return RAW_EXTENSIONS.has(extensionOf(fileName))
}

function isJpeg(fileName) {
  return JPEG_EXTENSIONS.has(extensionOf(fileName))
}

// The name the camera gave the shot, the same for its raw file and its JPEG.
function shotName(fileName) {
  const dot = fileName.lastIndexOf('.')

  return (dot === -1 ? fileName : fileName.slice(0, dot)).toLowerCase()
}

function extensionOf(fileName) {
  const dot = fileName.lastIndexOf('.')

  return dot === -1 ? '' : fileName.slice(dot + 1).toLowerCase()
}

// Hidden files a Mac or a camera leaves in a folder: not pictures, and not worth a line each.
function isCameraBookkeeping(fileName) {
  return fileName.startsWith('.')
}

function reasonSetAside(fileName) {
  const advice = UNREADABLE_PICTURE_ADVICE.get(extensionOf(fileName))

  return advice ?? 'not a JPEG, PNG, WebP, Nikon raw (NEF) or Canon raw (CR2) picture.'
}
