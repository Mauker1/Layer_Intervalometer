// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'

import { RawPreviewMissing, jpegInsideRaw, jpegTurnedAsShot, previewInsideRaw } from '../raw_preview.mjs'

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

test('a file that is not TIFF-based is refused with a reason', () => {
  assert.throws(() => previewInsideRaw(Uint8Array.of(0xff, 0xd8, 0xff, 0xe0, 0, 0, 0, 0)), RawPreviewMissing)
})
