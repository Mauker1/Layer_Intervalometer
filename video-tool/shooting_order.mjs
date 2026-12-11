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
// A Nikon, Canon or Olympus raw file (NEF, CR2, ORF) is a picture too: raw_preview.mjs opens the
// JPEG the camera keeps inside it. A camera set to RAW + JPEG writes both for every shot,
// DSC_0010.NEF beside DSC_0010.JPG, and one shot is one frame: the JPEG is used and the raw file is
// set aside.
//
// Olympus has laid its raw files out in more than one way, and the page reads one of them, read
// from one camera. So an ORF is looked inside when it is chosen, and one laid out otherwise is set
// aside with its reason (`withRawLayoutsChecked`), rather than stopping the video halfway. A NEF or
// CR2 that cannot be read is a damaged file, and still stops the video, naming it.

const RAW_EXTENSIONS = new Set(['nef', 'cr2', 'orf'])
const RAWS_LOOKED_INSIDE_WHEN_CHOSEN = new Set(['orf'])
const RAW_LAID_OUT_OTHERWISE = 'an Olympus raw file laid out in a way this page cannot read yet: shoot JPEG, or export JPEGs from the raw files first.'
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

/**
 * The pictures with every ORF looked inside: one whose JPEG the page cannot find is set aside.
 * @template {{ name: string }} PictureFile
 * @param {{ pictures: PictureFile[], setAside: { name: string, reason: string }[] }} order
 * @param {(picture: PictureFile) => Promise<boolean>} isLaidOutAsKnown
 */
export async function withRawLayoutsChecked(order, isLaidOutAsKnown) {
  // One file at a time: each look reads the start of a file, and a card can hold hundreds.
  const looked = []
  for (const picture of order.pictures) {
    looked.push(!RAWS_LOOKED_INSIDE_WHEN_CHOSEN.has(extensionOf(picture.name)) || await isLaidOutAsKnown(picture))
  }
  const laidOutOtherwise = order.pictures
    .filter((_, position) => !looked[position])
    .map((picture) => ({ name: picture.name, reason: RAW_LAID_OUT_OTHERWISE }))

  return {
    pictures: order.pictures.filter((_, position) => looked[position]),
    setAside: [...order.setAside, ...laidOutOtherwise],
  }
}

/** A Nikon, Canon or Olympus raw file, whose picture is the JPEG inside it (raw_preview.mjs). */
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

  return advice ?? 'not a JPEG, PNG, WebP, or Nikon, Canon or Olympus raw (NEF, CR2, ORF) picture.'
}
