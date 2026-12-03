import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { createInterface } from 'node:readline'

const root = path.resolve(import.meta.dirname, '..')
const state = await mkdtemp(path.join(tmpdir(), 'glance-integration-'))
const binary = process.env.GLANCE_BIN || path.join(root, 'web', 'vendor', 'glance')

async function launch() {
  const child = spawn(process.execPath, ['server.mjs'], {
    cwd: root,
    env: { ...process.env, GLANCE_BIN: binary, GLANCE_DATA_DIR: state, PORT: '0' },
    stdio: ['ignore', 'pipe', 'inherit'],
    windowsHide: true,
  })
  const closed = once(child, 'exit')
  const lines = createInterface({ input: child.stdout })
  let timer
  try {
    const url = await Promise.race([
      (async () => {
        for await (const line of lines) {
          const match = line.match(/^Glance adapter listening at (http:\/\/127\.0\.0\.1:\d+)$/)
          if (match) return match[1]
        }
        throw new Error('Glance did not start listening')
      })(),
      new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('Adapter startup timed out')), 15000) }),
    ])
    return {
      async get(route) {
        const response = await fetch(url + route)
        assert.equal(response.status, 200, await response.clone().text().then(text => text.slice(0, 500)))
        return response
      },
      save(value, origin = url) {
        return fetch(url + '/__glance/api/settings', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json', Origin: origin },
          body: JSON.stringify(value),
        })
      },
      async close() {
        child.kill('SIGTERM')
        await closed
      },
    }
  } catch (error) {
    child.kill('SIGTERM')
    await closed
    throw error
  } finally {
    clearTimeout(timer)
  }
}

let app
try {
  app = await launch()
  const originalHome = await (await app.get('/')).text()
  assert.ok(originalHome.includes('Glance 官方项目'), 'Glance rendered the default bookmarks')
  assert.ok(originalHome.includes('href="/feeds"'), 'Navigation has a second page')
  assert.ok(originalHome.includes('aria-busy="false"'), 'Rendered page is ready for the native window')

  const settings = await (await app.get('/__glance/api/settings')).json()
  assert.deepEqual(settings.rss, [])
  const next = {
    ...settings,
    rss: [{ title: '离线更新', url: 'sample' }],
    bookmarks: [...settings.bookmarks, { title: '资料分组', links: [{ title: '独立书签', url: 'https://example.org/guide' }] }],
  }
  assert.equal((await app.save(next, 'https://foreign.example')).status, 403)
  const save = await app.save(next)
  assert.equal(save.status, 200, await save.clone().text())
  assert.equal((await save.json()).revision, 1)
  assert.equal((await app.save(next)).status, 409)
  assert.equal((await app.save({ ...next, revision: 1, rss: [{ title: '坏地址', url: 'file:///private' }] })).status, 400)
  const rss = await (await app.get('/feeds')).text()
  assert.ok(rss.includes('本机 RSS 验收示例'), 'Glance displayed the bundled RSS item through its own feed renderer')
  assert.ok((await (await app.get('/home')).text()).includes('独立书签'), 'Glance displayed the new group')
  console.log('PASS original dashboard, two pages, RSS, bookmark group, and conflicting or invalid saves')

  await app.close()
  app = undefined
  app = await launch()
  const saved = JSON.parse(await readFile(path.join(state, 'settings.json'), 'utf8'))
  assert.deepEqual(saved, { ...next, revision: 1 })
  assert.deepEqual(await (await app.get('/__glance/api/settings')).json(), saved)
  assert.ok((await (await app.get('/feeds')).text()).includes('本机 RSS 验收示例'))
  assert.ok((await (await app.get('/')).text()).includes('独立书签'))
  console.log('PASS new process restored both the RSS setting and bookmark data')
} finally {
  if (app) await app.close()
  await rm(state, { recursive: true, force: true })
}
