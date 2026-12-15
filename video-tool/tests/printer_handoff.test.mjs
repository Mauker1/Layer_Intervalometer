// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'

import { HANDOFF_KINDS, HandoffRefused, handoffReceiver, isJpeg } from '../printer_handoff.mjs'

const PRINTER = 'http://printer.example'
const ANOTHER_PAGE = 'http://elsewhere.example'
const FOLDER = '2026-12-14-0103-cube'

function jpegBytes(fill = 7) {
  return new Uint8Array([0xff, 0xd8, 0xff, 0xe0, fill, 0xff, 0xd9]).buffer
}

function start(count, folder = FOLDER) {
  return { kind: HANDOFF_KINDS.start, folder, count }
}

function picture(name, bytes = jpegBytes()) {
  return { kind: HANDOFF_KINDS.picture, name, bytes }
}

const END = { kind: HANDOFF_KINDS.end }

function refusedWith(words) {
  return (refusal) => refusal instanceof HandoffRefused && refusal.message.includes(words)
}

test('a folder sent in order comes out as JPEG files in that order', async () => {
  const receiver = handoffReceiver()

  assert.deepEqual(receiver.take(start(2), PRINTER), { step: 'started', folder: FOLDER, expected: 2 })
  assert.deepEqual(receiver.take(picture('00001.jpg', jpegBytes(1)), PRINTER), { step: 'received', folder: FOLDER, count: 1, expected: 2 })
  receiver.take(picture('00002.jpg', jpegBytes(2)), PRINTER)
  const complete = receiver.take(END, PRINTER)

  assert.equal(complete.step, 'complete')
  assert.equal(complete.folder, FOLDER)
  assert.deepEqual(complete.files.map((file) => [file.name, file.type]), [['00001.jpg', 'image/jpeg'], ['00002.jpg', 'image/jpeg']])
  assert.equal(new Uint8Array(await complete.files[1].arrayBuffer())[4], 2)
})

test('a message that is not part of the talk is passed over', () => {
  const receiver = handoffReceiver()

  assert.equal(receiver.take('hello', PRINTER), null)
  assert.equal(receiver.take({ kind: 'someone-else/start' }, PRINTER), null)
  assert.equal(receiver.take(null, PRINTER), null)
})

test('a picture before the start is refused', () => {
  assert.throws(() => handoffReceiver().take(picture('00001.jpg'), PRINTER), refusedWith('before the printer said'))
})

test('a picture from another page than the one that started is refused', () => {
  const receiver = handoffReceiver()
  receiver.take(start(2), PRINTER)

  assert.throws(() => receiver.take(picture('00001.jpg'), ANOTHER_PAGE), refusedWith('another page'))
})

test('a picture that is not a JPEG is refused, whatever its name says', () => {
  const receiver = handoffReceiver()
  receiver.take(start(1), PRINTER)
  const pretending = new TextEncoder().encode('<html>not a picture').buffer

  assert.throws(() => receiver.take(picture('00001.jpg', pretending), PRINTER), refusedWith('not a JPEG'))
})

test('a name with a path or of another kind of file is refused', () => {
  ;['../00001.jpg', 'a/00001.jpg', '00001.png', '.hidden.jpg', ''].forEach((name) => {
    const receiver = handoffReceiver()
    receiver.take(start(1), PRINTER)

    assert.throws(() => receiver.take(picture(name), PRINTER), refusedWith('named in a way'), name)
  })
})

test('a picture without its bytes is refused', () => {
  const receiver = handoffReceiver()
  receiver.take(start(1), PRINTER)

  assert.throws(() => receiver.take({ kind: HANDOFF_KINDS.picture, name: '00001.jpg', bytes: 'ffd8ff' }, PRINTER), refusedWith('without its bytes'))
})

test('more pictures than announced, or fewer at the end, are refused', () => {
  const tooMany = handoffReceiver()
  tooMany.take(start(1), PRINTER)
  tooMany.take(picture('00001.jpg'), PRINTER)
  assert.throws(() => tooMany.take(picture('00002.jpg'), PRINTER), refusedWith('more pictures'))

  const tooFew = handoffReceiver()
  tooFew.take(start(3), PRINTER)
  tooFew.take(picture('00001.jpg'), PRINTER)
  assert.throws(() => tooFew.take(END, PRINTER), refusedWith('sent 1 of the 3'))
})

test('a start with no pictures, too many, or an odd folder name is refused', () => {
  assert.throws(() => handoffReceiver().take(start(0), PRINTER), refusedWith('announced 0'))
  assert.throws(() => handoffReceiver().take(start(20001), PRINTER), refusedWith('announced 20001'))
  assert.throws(() => handoffReceiver().take(start('3'), PRINTER), refusedWith('announced 3'))
  assert.throws(() => handoffReceiver().take(start(1, '../etc'), PRINTER), refusedWith('named the folder'))
})

test('once refused, the rest of the talk is refused too, and a second start is never taken', () => {
  const refused = handoffReceiver()
  refused.take(start(2), PRINTER)
  assert.throws(() => refused.take(picture('00001.jpg', new ArrayBuffer(4)), PRINTER))
  assert.throws(() => refused.take(picture('00002.jpg'), PRINTER), refusedWith('not a JPEG'))

  const restarted = handoffReceiver()
  restarted.take(start(1), PRINTER)
  assert.throws(() => restarted.take(start(1), ANOTHER_PAGE), refusedWith('second time'))
})

test('a JPEG is known by its first three bytes', () => {
  assert.equal(isJpeg(jpegBytes()), true)
  assert.equal(isJpeg(new Uint8Array([0xff, 0xd8]).buffer), false)
  assert.equal(isJpeg(new Uint8Array([0x89, 0x50, 0x4e, 0x47]).buffer), false)
})
