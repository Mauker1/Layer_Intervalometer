// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'

import { RawPreviewMissing, isLaidOutAsKnown, jpegInsideRaw, jpegTurnedAsShot, previewInsideRaw } from '../raw_preview.mjs'

const SMALL_PREVIEW = Uint8Array.of(0xff, 0xd8, 0x11, 0xff, 0xd9)
const LARGE_PREVIEW = Uint8Array.of(0xff, 0xd8, 0x22, 0x22, 0x22, 0x22, 0xff, 0xd9)

// A NEF laid out as a D7000 lays it out: a first directory with the orientation and two SubIFDs,
// one holding the large JPEG and one the raw data; a second directory in the chain with a small JPEG.
function pretendNef({ littleEndian = false, orientation = 1, withPreviews = true } = {}) {
  const bytes = new Uint8Array(512)
  const view = new DataView(bytes.buffer)
  const short = (offset, value) => view.setUint16(offset, value, littleEndian)
  const long = (offset, value) => view.setUint32(offset, value, littleEndian)
  const writeDirectory = (offset, entries, next) => {
    short(offset, entries.length)
    entries.forEach(([tag, type, count, value], entryNumber) => {
      const entry = offset + 2 + entryNumber * 12
      short(entry, tag)
      short(entry + 2, type)
      long(entry + 4, count)
      if (type === 3) short(entry + 8, value)
      else long(entry + 8, value)
    })
    long(offset + 2 + entries.length * 12, next)
  }
  bytes.set(littleEndian ? [0x49, 0x49, 0x2a, 0x00] : [0x4d, 0x4d, 0x00, 0x2a])
  long(4, 8)
  writeDirectory(8, [[0x0112, 3, 1, orientation], [0x014a, 4, 2, 100]], 300)
  long(100, 160)
  long(104, 240)
  const previewTags = (start, length) => (withPreviews ? [[0x0201, 4, 1, start], [0x0202, 4, 1, length]] : [])
  writeDirectory(300, previewTags(400, SMALL_PREVIEW.length), 0)
  writeDirectory(160, [[0x0103, 3, 1, 6], ...previewTags(420, LARGE_PREVIEW.length)], 0)
  writeDirectory(240, [[0x0100, 4, 1, 4992], [0x0101, 4, 1, 3280]], 0)
  bytes.set(SMALL_PREVIEW, 400)
  bytes.set(LARGE_PREVIEW, 420)

  return bytes
}

test('the largest JPEG inside a big-endian NEF is found, as a D7000 writes it', () => {
  const preview = previewInsideRaw(pretendNef())

  assert.deepEqual(preview, { jpegStart: 420, jpegLength: LARGE_PREVIEW.length, orientation: 1 })
})

test('a little-endian file is read the same way', () => {
  const preview = previewInsideRaw(pretendNef({ littleEndian: true, orientation: 6 }))

  assert.deepEqual(preview, { jpegStart: 420, jpegLength: LARGE_PREVIEW.length, orientation: 6 })
})

test('the JPEG comes out as a file of its own, byte for byte, when the camera was upright', async () => {
  const jpeg = await jpegInsideRaw(new Blob([pretendNef()]))

  assert.equal(jpeg.type, 'image/jpeg')
  assert.deepEqual(new Uint8Array(await jpeg.arrayBuffer()), LARGE_PREVIEW)
})

test('a turned camera\'s orientation is written into the JPEG as an Exif block a reader can follow', () => {
  const turned = jpegTurnedAsShot(LARGE_PREVIEW, 8)
  const tiff = turned.subarray(12)
  const view = new DataView(tiff.buffer, tiff.byteOffset)

  assert.deepEqual([...turned.subarray(0, 4)], [0xff, 0xd8, 0xff, 0xe1])
  assert.equal((turned[4] << 8) | turned[5], turned.length - LARGE_PREVIEW.length - 2, 'the block\'s length, after its marker')
  assert.equal(new TextDecoder().decode(turned.subarray(6, 10)), 'Exif')
  assert.equal(view.getUint16(8), 1, 'one entry')
  assert.equal(view.getUint16(10), 0x0112, 'the orientation tag')
  assert.equal(view.getUint16(18), 8, 'its value')
  assert.deepEqual([...turned.subarray(turned.length - LARGE_PREVIEW.length + 2)], [...LARGE_PREVIEW.subarray(2)])
})

test('directories past the start that was read are found by reading the whole file', async () => {
  const jpeg = await jpegInsideRaw(new Blob([pretendNef()]), 64)

  assert.deepEqual(new Uint8Array(await jpeg.arrayBuffer()), LARGE_PREVIEW)
})

test('a raw file with no JPEG inside it says so, rather than making a gap', async () => {
  await assert.rejects(jpegInsideRaw(new Blob([pretendNef({ withPreviews: false })])), RawPreviewMissing)
})

const CR2_PREVIEW = Uint8Array.of(0xff, 0xd8, 0x33, 0x33, 0x33, 0x33, 0x33, 0x33, 0xff, 0xd9)
const CR2_RAW_DATA = Uint8Array.of(0xff, 0xd8, 0xff, 0xc3, 0x44, 0x44, 0x44, 0x44, 0x44, 0x44, 0x44, 0x44, 0xff, 0xd9)

// A CR2 laid out as a Canon EOS 1000D lays it out (read from one, 2026-12-11), little-endian: the
// first directory's own image is the JPEG preview, in one strip; the second holds a 160 x 120
// thumbnail by 0x201 and 0x202; the third a small uncompressed picture; the last the raw data, a
// lossless JPEG larger than all of them, which a browser cannot open.
function pretendCr2({ orientation = 1, previewStrips = 1 } = {}) {
  const bytes = new Uint8Array(640)
  const view = new DataView(bytes.buffer)
  const short = (offset, value) => view.setUint16(offset, value, true)
  const long = (offset, value) => view.setUint32(offset, value, true)
  const writeDirectory = (offset, entries, next) => {
    short(offset, entries.length)
    entries.forEach(([tag, type, count, value], entryNumber) => {
      const entry = offset + 2 + entryNumber * 12
      short(entry, tag)
      short(entry + 2, type)
      long(entry + 4, count)
      if (type === 3) short(entry + 8, value)
      else long(entry + 8, value)
    })
    long(offset + 2 + entries.length * 12, next)
  }
  bytes.set([0x49, 0x49, 0x2a, 0x00, 0x10, 0x00, 0x00, 0x00, 0x43, 0x52, 0x02, 0x00])
  writeDirectory(16, [
    [0x0100, 3, 1, 1936], [0x0101, 3, 1, 1288], [0x0103, 3, 1, 6],
    [0x0111, 4, previewStrips, 500], [0x0112, 3, 1, orientation], [0x0117, 4, previewStrips, CR2_PREVIEW.length],
  ], 120)
  writeDirectory(120, [[0x0201, 4, 1, 480], [0x0202, 4, 1, SMALL_PREVIEW.length]], 160)
  writeDirectory(160, [[0x0100, 3, 1, 486], [0x0103, 3, 1, 1], [0x0111, 4, 1, 600], [0x0117, 4, 1, 30]], 220)
  writeDirectory(220, [[0x0103, 3, 1, 6], [0x0111, 4, 1, 520], [0x0117, 4, 1, CR2_RAW_DATA.length]], 0)
  bytes.set(SMALL_PREVIEW, 480)
  bytes.set(CR2_PREVIEW, 500)
  bytes.set(CR2_RAW_DATA, 520)

  return bytes
}

test('in a CR2 the first directory\'s JPEG is taken: not the thumbnail, not the raw data', () => {
  const preview = previewInsideRaw(pretendCr2())

  assert.deepEqual(preview, { jpegStart: 500, jpegLength: CR2_PREVIEW.length, orientation: 1 })
})

test('a CR2\'s JPEG comes out byte for byte, and turned as the camera was', async () => {
  const upright = await jpegInsideRaw(new Blob([pretendCr2()]))
  const turned = await jpegInsideRaw(new Blob([pretendCr2({ orientation: 6 })]))

  assert.deepEqual(new Uint8Array(await upright.arrayBuffer()), CR2_PREVIEW)
  assert.deepEqual([...new Uint8Array(await turned.arrayBuffer()).subarray(0, 4)], [0xff, 0xd8, 0xff, 0xe1])
})

test('a first directory whose image is in several strips is not taken as a JPEG', () => {
  const preview = previewInsideRaw(pretendCr2({ previewStrips: 2 }))

  assert.deepEqual(preview, { jpegStart: 480, jpegLength: SMALL_PREVIEW.length, orientation: 1 })
})

const ORF_PREVIEW = Uint8Array.of(0xff, 0xd8, 0x55, 0x55, 0x55, 0x55, 0x55, 0xff, 0xd9)

// An ORF laid out as an Olympus E-M10 Mark IV lays it out (read from one, 2026-12-11): "IIRO", a
// first directory holding the raw data uncompressed and pointing to the Exif directory, whose maker
// note is a block marked "OLYMPUS", then its own byte order, then a directory at 12 bytes in. Its
// camera settings (0x2020, an IFD) give the JPEG's start and length, counted from the block's start.
function pretendOrf({ noteMark = 'OLYMPUS\0', noteOrder = 'II', withSettings = true, orientation = 1, directoryAt = 12, thumbnail = false } = {}) {
  const bytes = new Uint8Array(768)
  const view = new DataView(bytes.buffer)
  const writeDirectory = (offset, entries, next, littleEndian) => {
    view.setUint16(offset, entries.length, littleEndian)
    entries.forEach(([tag, type, count, value], entryNumber) => {
      const entry = offset + 2 + entryNumber * 12
      view.setUint16(entry, tag, littleEndian)
      view.setUint16(entry + 2, type, littleEndian)
      view.setUint32(entry + 4, count, littleEndian)
      if (type === 3) view.setUint16(entry + 8, value, littleEndian)
      else view.setUint32(entry + 8, value, littleEndian)
    })
    view.setUint32(offset + 2 + entries.length * 12, next, littleEndian)
  }
  bytes.set([0x49, 0x49, 0x52, 0x4f, 0x08, 0x00, 0x00, 0x00])
  writeDirectory(8, [
    [0x0100, 4, 1, 5200], [0x0103, 3, 1, 1], [0x0111, 4, 1, 700], [0x0112, 3, 1, orientation],
    [0x0117, 4, 1, 60], [0x8769, 4, 1, 120],
    ...(thumbnail ? [[0x0201, 4, 1, 720], [0x0202, 4, 1, SMALL_PREVIEW.length]] : []),
  ], 0, true)
  bytes.set(SMALL_PREVIEW, 720)
  const note = 200
  writeDirectory(120, [[0x927c, 7, 400, note]], 0, true)
  bytes.set([...noteMark].map((character) => character.charCodeAt(0)), note)
  bytes.set([...noteOrder].map((character) => character.charCodeAt(0)), note + noteMark.length)
  const noteLittle = noteOrder !== 'MM'
  const settingsEntry = withSettings ? [[0x2020, 13, 1, 100]] : []
  writeDirectory(note + directoryAt, [[0x0100, 7, 8, 80], ...settingsEntry], 0, noteLittle)
  writeDirectory(note + 100, [[0x0100, 4, 1, 1], [0x0101, 4, 1, 300], [0x0102, 4, 1, ORF_PREVIEW.length]], 0, noteLittle)
  bytes.set(ORF_PREVIEW, note + 300)

  return bytes
}

test('in an ORF the JPEG the Olympus maker note points to is taken, counted from the note', async () => {
  const preview = previewInsideRaw(pretendOrf())
  const jpeg = await jpegInsideRaw(new Blob([pretendOrf()]))

  assert.deepEqual(preview, { jpegStart: 500, jpegLength: ORF_PREVIEW.length, orientation: 1 })
  assert.deepEqual(new Uint8Array(await jpeg.arrayBuffer()), ORF_PREVIEW)
})

test('an Olympus maker note in the other byte order than the file is read in its own', () => {
  const preview = previewInsideRaw(pretendOrf({ noteOrder: 'MM' }))

  assert.deepEqual(preview, { jpegStart: 500, jpegLength: ORF_PREVIEW.length, orientation: 1 })
})

test('an ORF laid out as the page knows is said to be, so it is not set aside', async () => {
  assert.equal(await isLaidOutAsKnown(new Blob([pretendOrf()])), true)
})

test('an OM System ORF, its maker note marked "OM SYSTEM" with its directory 16 bytes in, is read', () => {
  const preview = previewInsideRaw(pretendOrf({ noteMark: 'OM SYSTEM\0\0\0', directoryAt: 16 }))

  assert.deepEqual(preview, { jpegStart: 500, jpegLength: ORF_PREVIEW.length, orientation: 1 })
})

// The oldest layout, an E-500's: "OLYMP", the file's own byte order, the directory 8 bytes in, and
// offsets counted from the file's start, so the JPEG's start is the settings' number itself.
test('an older ORF, its maker note marked "OLYMP" with offsets from the file\'s start, is read', () => {
  const bytes = pretendOrf({ noteMark: 'OLYMP\0', noteOrder: '', directoryAt: 8 })
  const view = new DataView(bytes.buffer)
  const settings = 200 + 100
  view.setUint32(200 + 8 + 2 + 12 + 8, settings, true)
  view.setUint32(settings + 2 + 12 + 8, 500, true)

  assert.deepEqual(previewInsideRaw(bytes), { jpegStart: 500, jpegLength: ORF_PREVIEW.length, orientation: 1 })
})

test('an ORF laid out otherwise is not guessed at: another maker note, no camera settings', async () => {
  const otherNote = pretendOrf({ noteMark: 'PANASONIC\0' })
  const noSettings = pretendOrf({ withSettings: false })

  assert.throws(() => previewInsideRaw(otherNote), RawPreviewMissing)
  assert.equal(await isLaidOutAsKnown(new Blob([otherNote])), false)
  assert.equal(await isLaidOutAsKnown(new Blob([noSettings])), false)
})

test('an ORF whose only readable JPEG is a TIFF thumbnail is set aside, not shown at 160 x 120', async () => {
  const thumbnailOnly = pretendOrf({ noteMark: 'PANASONIC\0', thumbnail: true })

  assert.equal(await isLaidOutAsKnown(new Blob([thumbnailOnly])), false)
})

const CR3_JPEG = Uint8Array.of(0xff, 0xd8, 0x66, 0x66, 0x66, 0x66, 0x66, 0x66, 0x66, 0xff, 0xd9)

// A CR3 laid out as eight Canon bodies lay it out (read 2026-12-11): an ISO media file whose movie
// box starts with Canon's own box, holding a TIFF block ("CMT1") with the orientation, then the
// tracks. The first track's sample entry is "CRAW", its one sample the JPEG, at the chunk offset its
// "co64" gives, as long as its "stsz" says.
function pretendCr3({ sampleEntry = 'CRAW', orientation = 1, sizeInList = false, smallOffsets = false } = {}) {
  const box = (type, ...contents) => {
    const body = contents.flatMap((part) => [...part])
    const head = new Uint8Array(8)
    new DataView(head.buffer).setUint32(0, 8 + body.length)
    head.set([...type].map((character) => character.charCodeAt(0)), 4)

    return Uint8Array.from([...head, ...body])
  }
  const longs = (...numbers) => {
    const bytes = new Uint8Array(numbers.length * 4)
    numbers.forEach((number, position) => new DataView(bytes.buffer).setUint32(position * 4, number))

    return bytes
  }
  const tiff = Uint8Array.of(0x4d, 0x4d, 0x00, 0x2a, 0, 0, 0, 8, 0, 1, 0x01, 0x12, 0, 3, 0, 0, 0, 1, 0, orientation, 0, 0, 0, 0, 0, 0, 0, 0)
  const canon = box('uuid', new Uint8Array(16), box('CMT1', tiff))
  const sampleDescription = box('stsd', longs(0, 1), box(sampleEntry, new Uint8Array(8)))
  const sizes = sizeInList ? box('stsz', longs(0, 0, 1, CR3_JPEG.length)) : box('stsz', longs(0, CR3_JPEG.length, 1))
  const jpegAt = 600
  const offsets = smallOffsets ? box('stco', longs(0, 1, jpegAt)) : box('co64', longs(0, 1, 0, jpegAt))
  const firstTrack = box('trak', box('tkhd', new Uint8Array(4)), box('mdia', box('minf', box('stbl', sampleDescription, sizes, offsets))))
  const file = new Uint8Array(700)
  const start = [...box('ftyp', Uint8Array.from('crx ', (character) => character.charCodeAt(0))), ...box('moov', canon, firstTrack)]
  file.set(start)
  file.set(CR3_JPEG, jpegAt)

  return file
}

test('in a CR3 the JPEG of the first track is taken, where its chunk offset and sample size say', async () => {
  const jpeg = await jpegInsideRaw(new Blob([pretendCr3()]))

  assert.deepEqual(previewInsideRaw(pretendCr3()), { jpegStart: 600, jpegLength: CR3_JPEG.length, orientation: 1 })
  assert.deepEqual(new Uint8Array(await jpeg.arrayBuffer()), CR3_JPEG)
})

test('a CR3 with 32-bit offsets, or its sample size in a list, is read the same way', () => {
  const preview = previewInsideRaw(pretendCr3({ smallOffsets: true, sizeInList: true }))

  assert.deepEqual(preview, { jpegStart: 600, jpegLength: CR3_JPEG.length, orientation: 1 })
})

test('a CR3\'s orientation is read from the TIFF block in Canon\'s box', () => {
  assert.equal(previewInsideRaw(pretendCr3({ orientation: 6 })).orientation, 6)
})

test('a CR3 whose first track is not the JPEG is set aside, not guessed at', async () => {
  const otherFirstTrack = pretendCr3({ sampleEntry: 'CTMD' })

  assert.throws(() => previewInsideRaw(otherFirstTrack), RawPreviewMissing)
  assert.equal(await isLaidOutAsKnown(new Blob([otherFirstTrack])), false)
  assert.equal(await isLaidOutAsKnown(new Blob([pretendCr3()])), true)
})

test('a file that is not TIFF-based is refused with a reason', () => {
  assert.throws(() => previewInsideRaw(Uint8Array.of(0xff, 0xd8, 0xff, 0xe0, 0, 0, 0, 0)), RawPreviewMissing)
})
