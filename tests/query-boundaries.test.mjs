import assert from 'node:assert/strict'
import { test } from 'node:test'
import { copyFileSync, mkdtempSync, rmdirSync, unlinkSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js'

test('read-only message queries on synthetic pages', async t => {
  // Only the MCP entry point and a fake runtime go into this directory.
  // The production runtime is never imported, even when a test fails.
  const root = mkdtempSync(fileURLToPath(new URL('./test-profile-', import.meta.url)))
  const entry = join(root, 'reader.mjs')
  const runtime = join(root, 'runtime.mjs')
  t.after(() => {
    for (const file of [entry, runtime]) {
      try { unlinkSync(file) } catch (err) { if (err.code !== 'ENOENT') throw err }
    }
    rmdirSync(root)
  })
  copyFileSync(new URL('../app/reader.mjs', import.meta.url), entry)
  copyFileSync(new URL('./sample-pages.mjs', import.meta.url), runtime)
  const client = new Client({ name: 'query-boundaries', version: '1' })
  const call = args => client.callTool({ name: 'weflow_get_messages', arguments: args })
  async function read(args) {
    const r = await call(args)
    assert.ok(!r.isError, r.content[0].text)
    return JSON.parse(r.content[0].text)
  }

  try {
    await client.connect(new StdioClientTransport({ command: process.execPath, args: [entry] }))
    await t.test('Beijing dates include both endpoints, not next midnight', async () => {
      const r = await read({ talker: 'midnight', start: '2026-12-31', end: '2026-12-31' })
      assert.deepEqual(r.messages.map(m => m.content), ['跨年夜', '早上'])
      assert.equal(r.scanned, 3) // the end date is applied after the page is read
      assert.equal(r.moreMayExist, false)
    })
    await t.test('reversed and invalid dates are errors, not zero hits', async () => {
      for (const form of [{ start: '2026-02-29' }, { start: '2027-01-01', end: '2026-12-31' }]) {
        const r = await call({ talker: 'midnight', ...form })
        assert.equal(r.isError, true)
        assert.match(r.content[0].text, /日期/)
      }
    })
    await t.test('a match beyond eight pages is outside this scan', async () => {
      for (const limit of [5, 30]) {
        const r = await read({ talker: 'busy', keyword: '改期', limit })
        assert.deepEqual(r.messages, [])
        assert.equal(r.scanned, 240)
        assert.equal(r.moreMayExist, true)
      }
    })
    await t.test('a return limit is not a scan limit', async () => {
      const r = await read({ talker: 'midnight', limit: 1 })
      assert.equal(r.messages.length, 1)
      assert.equal(r.scanned, 4)
      assert.equal(r.moreMayExist, true)
    })
    await t.test('a match can fall outside the returned excerpt', async () => {
      const r = await read({ talker: 'long', keyword: '改期' })
      assert.equal(r.messages.length, 1)
      assert.equal(r.messages[0].content, '甲'.repeat(4000))
    })
    await t.test('the last page does not certify every shard was opened', async () => {
      const r = await read({ talker: 'partial' })
      assert.equal(r.scanned, 1)
      assert.equal(r.moreMayExist, false)
      assert.deepEqual(r.coverage, { scanned: 2, opened: 1, failed: 1 })
    })
  } finally {
    await client.close()
  }
})
