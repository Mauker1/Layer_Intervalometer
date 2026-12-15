// SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
// SPDX-License-Identifier: AGPL-3.0-or-later
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const VIDEO_TOOL_DIR = new URL('../', import.meta.url)

function videoToolFile(fileName) {
  return readFileSync(new URL(fileName, VIDEO_TOOL_DIR), 'utf8')
}

const TOOL_VERSION = videoToolFile('VERSION').trim()

test('the version is three numbers', () => {
  assert.match(TOOL_VERSION, /^\d+\.\d+\.\d+$/)
})

test('the page footer names the version in VERSION', () => {
  const footerVersion = videoToolFile('index.html').match(/<span id="tool-version">([^<]*)<\/span>/)

  assert.ok(footerVersion, 'the footer has no tool-version span')
  assert.equal(footerVersion[1], TOOL_VERSION)
})

test('the newest changelog entry is the version in VERSION', () => {
  const newestHeading = videoToolFile('CHANGELOG.md').match(/^## (\S+)$/m)

  assert.ok(newestHeading, 'the changelog has no version heading')
  assert.equal(newestHeading[1], TOOL_VERSION)
})
