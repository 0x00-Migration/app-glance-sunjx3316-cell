import assert from 'node:assert/strict'
import { test } from 'node:test'
import { defaultSettings, validateSettings, renderGlanceConfig } from '../src/config.mjs'

test('renders independent Glance pages with saved bookmarks and the local RSS asset', () => {
  const settings = validateSettings({
    revision: 7,
    rss: [{ title: '社区消息', url: 'sample' }],
    bookmarks: [{ title: '资料', links: [{ title: '使用指南', url: 'https://example.org/help' }] }],
  })
  const config = renderGlanceConfig(settings, { port: 43721, assetsDir: '/tmp/glance-assets' })
  assert.equal(config.server.host, '127.0.0.1')
  assert.equal(config.server.port, 43721)
  assert.equal(config.server['assets-path'], '/tmp/glance-assets')
  assert.deepEqual(config.pages.map(page => page.slug), ['home', 'feeds'])
  assert.equal(config.pages[0].columns[0].widgets[0].groups[0].links[0].title, '使用指南')
  assert.equal(config.pages[1].columns[0].widgets[0].feeds[0].url, 'http://127.0.0.1:43721/assets/sample.xml')
})

test('validates saved state and rejects unsafe or malformed URLs', () => {
  const defaults = defaultSettings()
  assert.deepEqual(validateSettings(defaults), defaults)
  for (const url of ['file:///tmp/feed.xml', 'javascript:alert(1)', 'http://127.0.0.1/admin', 'https://user:secret@example.org/feed']) {
    assert.throws(() => validateSettings({ ...defaults, rss: [{ title: 'Feed', url }] }))
  }
  assert.throws(() => validateSettings({ ...defaults, revision: '1' }))
  assert.throws(() => validateSettings({ ...defaults, bookmarks: [{ title: '空分组', links: [] }] }))
})
