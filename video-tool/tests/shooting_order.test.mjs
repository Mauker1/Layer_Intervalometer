// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'

import { picturesInShootingOrder, withRawLayoutsChecked } from '../shooting_order.mjs'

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

test('an Olympus raw file (ORF) is a picture, and beside its JPEG it is set aside', () => {
  const alone = picturesInShootingOrder(named('PC110408.ORF', 'PC110407.ORF'))
  const besideJpeg = picturesInShootingOrder(named('PC110407.ORF', 'PC110407.JPG'))

  assert.deepEqual(orderOf(alone), ['PC110407.ORF', 'PC110408.ORF'])
  assert.deepEqual(orderOf(besideJpeg), ['PC110407.JPG'])
})

test('an ORF laid out in a way the page cannot read is set aside when chosen, the rest kept in order', async () => {
  const looked = []
  const isLaidOutAsKnown = async (picture) => {
    looked.push(picture.name)

    return picture.name !== 'PC110408.ORF'
  }
  const order = picturesInShootingOrder(named('PC110409.ORF', 'PC110408.ORF', 'PC110407.ORF', 'IMG_1.CR2', 'notes.txt'))
  const checked = await withRawLayoutsChecked(order, isLaidOutAsKnown)

  assert.deepEqual(orderOf(checked), ['IMG_1.CR2', 'PC110407.ORF', 'PC110409.ORF'])
  assert.deepEqual(looked, ['PC110407.ORF', 'PC110408.ORF', 'PC110409.ORF'], 'only the ORFs are looked inside')
  assert.equal(checked.setAside.length, 2)
  assert.deepEqual(checked.setAside[1], {
    name: 'PC110408.ORF',
    reason: 'an Olympus raw file laid out in a way this page cannot read yet: shoot JPEG, or export JPEGs from the raw files first.',
  })
})

test('a Sony raw file (ARW) and a newer Canon one (CR3) are pictures too', () => {
  const result = picturesInShootingOrder(named('DSC00839.ARW', 'IMG_0254.CR3', 'DSC00838.ARW'))

  assert.deepEqual(orderOf(result), ['DSC00838.ARW', 'DSC00839.ARW', 'IMG_0254.CR3'])
  assert.deepEqual(result.setAside, [])
})

test('a CR3 laid out in a way the page cannot read is set aside with its own reason', async () => {
  const order = picturesInShootingOrder(named('CSI_0001.CR3', 'IMG_0002.CR3'))
  const checked = await withRawLayoutsChecked(order, async (picture) => !picture.name.startsWith('CSI_'))

  assert.deepEqual(orderOf(checked), ['IMG_0002.CR3'])
  assert.match(checked.setAside[0].reason, /Canon raw file \(CR3\).*raw burst/)
})

test('the ORI an Olympus keeps beside a high-resolution shot is set aside, its ORF used', () => {
  const result = picturesInShootingOrder(named('P1010026.ORF', 'P1010026.ORI'))

  assert.deepEqual(orderOf(result), ['P1010026.ORF'])
  assert.match(result.setAside[0].reason, /its ORF is used/)
})

test('a raw file the page cannot open is set aside with what to do about it', () => {
  const [setAside] = picturesInShootingOrder(named('IMG_0001.DNG')).setAside

  assert.match(setAside.reason, /export JPEGs/)
})

test('an iPhone picture is named as one, with the setting that avoids it', () => {
  const [setAside] = picturesInShootingOrder(named('IMG_0001.HEIC')).setAside

  assert.match(setAside.reason, /Most Compatible/)
})

test('hidden files a Mac leaves behind are not reported as pictures set aside', () => {
  const result = picturesInShootingOrder(named('.DS_Store', '._DSC_0001.JPG', 'DSC_0001.JPG'))

  assert.deepEqual(result.setAside, [])
})
