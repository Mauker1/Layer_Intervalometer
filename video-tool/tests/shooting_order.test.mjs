// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'

import { picturesInShootingOrder } from '../shooting_order.mjs'

function named(...fileNames) {
  return fileNames.map((name) => ({ name }))
}

function orderOf(result) {
  return result.pictures.map((picture) => picture.name)
}

test('a camera\'s numbered pictures come out in the order they were taken', () => {
  const result = picturesInShootingOrder(named('DSC_0010.JPG', 'DSC_0002.JPG', 'DSC_0009.JPG'))

  assert.deepEqual(orderOf(result), ['DSC_0002.JPG', 'DSC_0009.JPG', 'DSC_0010.JPG'])
})

test('numbers without padding are read as numbers, not as text', () => {
  const result = picturesInShootingOrder(named('IMG_10.jpg', 'IMG_9.jpg', 'IMG_100.jpg'))

  assert.deepEqual(orderOf(result), ['IMG_9.jpg', 'IMG_10.jpg', 'IMG_100.jpg'])
})

test('JPEG, PNG and WebP are pictures, in either letter case', () => {
  const result = picturesInShootingOrder(named('a1.JPG', 'a2.jpeg', 'a3.png', 'a4.WEBP'))

  assert.equal(result.pictures.length, 4)
  assert.deepEqual(result.setAside, [])
})

test('a Nikon raw file is a picture, its JPEG read from inside it', () => {
  const result = picturesInShootingOrder(named('_DSC1063.NEF', '_DSC1062.NEF'))

  assert.deepEqual(orderOf(result), ['_DSC1062.NEF', '_DSC1063.NEF'])
  assert.deepEqual(result.setAside, [])
})

test('a raw file beside its JPEG (RAW + JPEG) is one frame: the JPEG, the raw set aside', () => {
  const result = picturesInShootingOrder(named('DSC_0001.JPG', 'DSC_0001.NEF', 'DSC_0002.jpg', 'DSC_0002.nef'))

  assert.deepEqual(orderOf(result), ['DSC_0001.JPG', 'DSC_0002.jpg'])
  assert.equal(result.setAside.length, 2)
  assert.match(result.setAside[0].reason, /the JPEG is used/)
})

test('a Canon raw file (CR2) is a picture too, and beside its JPEG it is set aside', () => {
  const alone = picturesInShootingOrder(named('_MG_4871.CR2', '_MG_4870.CR2'))
  const besideJpeg = picturesInShootingOrder(named('_MG_4870.CR2', '_MG_4870.JPG'))

  assert.deepEqual(orderOf(alone), ['_MG_4870.CR2', '_MG_4871.CR2'])
  assert.deepEqual(alone.setAside, [])
  assert.deepEqual(orderOf(besideJpeg), ['_MG_4870.JPG'])
  assert.match(besideJpeg.setAside[0].reason, /the JPEG is used/)
})

test('a raw file the page cannot open is set aside with what to do about it', () => {
  const [setAside] = picturesInShootingOrder(named('IMG_0001.CR3')).setAside

  assert.match(setAside.reason, /Canon raw file \(CR3\)/)
})

test('an iPhone picture is named as one, with the setting that avoids it', () => {
  const [setAside] = picturesInShootingOrder(named('IMG_0001.HEIC')).setAside

  assert.match(setAside.reason, /Most Compatible/)
})

test('hidden files a Mac leaves behind are not reported as pictures set aside', () => {
  const result = picturesInShootingOrder(named('.DS_Store', '._DSC_0001.JPG', 'DSC_0001.JPG'))

  assert.deepEqual(result.setAside, [])
})
