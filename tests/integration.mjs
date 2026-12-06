import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { createInterface } from 'node:readline'

const root = path.resolve(import.meta.dirname, '..')
const state = await mkdtemp(path.join(tmpdir(), 'glance-integration-'))
const emptyState = await mkdtemp(path.join(tmpdir(), 'glance-restart-'))
const binary = process.env.GLANCE_BIN || path.join(root, 'web', 'vendor', 'glance')

async function launch(directory = state) {
  const child = spawn(process.execPath, ['server.mjs'], {
    cwd: root,
    env: { ...process.env, GLANCE_BIN: binary, GLANCE_DATA_DIR: directory, PORT: '0' },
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
    function sendSettings(method, value, origin = url) {
      return fetch(url + '/__glance/api/settings', {
        method,
        headers: { 'Content-Type': 'application/json', Origin: origin },
        body: JSON.stringify(value),
        signal: AbortSignal.timeout(15000),
      })
    }
    return {
      async get(route) {
        const response = await fetch(url + route, { signal: AbortSignal.timeout(15000) })
        assert.equal(response.status, 200, await response.clone().text().then(text => text.slice(0, 500)))
        return response
      },
      save: (value, origin) => sendSettings('PUT', value, origin),
      restore: (value, origin) => sendSettings('POST', value, origin),
      async close() {
        const killTimer = setTimeout(() => child.kill('SIGKILL'), 10000)
        try {
          child.kill('SIGTERM')
          assert.deepEqual(await closed, [0, null], 'The adapter shut down cleanly')
        } finally {
          clearTimeout(killTimer)
        }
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

async function checkDashboard(app, bookmarks) {
  const home = await (await app.get('/')).text()
  assert.ok(home.includes('Glance 官方项目'), 'Glance rendered the default bookmarks')
  assert.ok(home.includes('href="/feeds"'), 'Navigation has a second page')
  assert.ok(home.includes('aria-busy="false"'), 'Rendered page is ready for the native window')
  for (const title of bookmarks) {
    assert.ok(home.includes(title), `Glance displayed the saved bookmark: ${title}`)
  }
  const rss = await (await app.get('/feeds')).text()
  assert.ok(rss.includes('本机 RSS 验收示例'), 'Glance displayed the bundled RSS item through its own feed renderer')
}

async function checkPersistedSettings(app, expected, directory = state) {
  assert.deepEqual(JSON.parse(await readFile(path.join(directory, 'settings.json'), 'utf8')), expected)
  const restored = await (await app.get('/__glance/api/settings')).json()
  assert.deepEqual(restored, expected)
  return restored
}

let app

async function reopen(directory) {
  const previous = app
  app = undefined
  await previous.close()
  app = await launch(directory)
}

try {
  app = await launch()
  assert.ok((await (await app.get('/')).text()).includes('Glance 官方项目'))

  const settings = await (await app.get('/__glance/api/settings')).json()
  assert.deepEqual(settings.rss, [])
  const firstLink = { title: '独立书签', url: 'https://example.org/guide' }
  const secondLink = { title: '复测书签', url: 'https://example.org/retest' }
  const group = { title: '资料分组', links: [firstLink] }
  const next = {
    ...settings,
    rss: [{ title: '离线更新', url: 'sample' }],
    bookmarks: [...settings.bookmarks, group],
  }
  assert.equal((await app.save(next, 'https://foreign.example')).status, 403)
  const save = await app.save(next)
  assert.equal(save.status, 200, await save.clone().text())
  const firstSaved = { ...next, revision: 1 }
  assert.deepEqual(await save.json(), firstSaved)
  assert.equal((await app.save(next)).status, 409)
  assert.equal((await app.save({ ...next, revision: 1, rss: [{ title: '坏地址', url: 'file:///private' }] })).status, 400)
  await checkDashboard(app, [firstLink.title])
  console.log('PASS round 1: original dashboard, both pages, feed, group and invalid-save checks')

  await reopen()
  const restored = await checkPersistedSettings(app, firstSaved)
  await checkDashboard(app, [firstLink.title])
  restored.bookmarks.find(item => item.title === group.title).links.push(secondLink)
  const saveAgain = await app.save(restored)
  const secondSaved = {
    ...firstSaved,
    revision: 2,
    bookmarks: [...settings.bookmarks, { ...group, links: [firstLink, secondLink] }],
  }
  assert.equal(saveAgain.status, 200, await saveAgain.clone().text())
  assert.deepEqual(await saveAgain.json(), secondSaved)
  await checkDashboard(app, [firstLink.title, secondLink.title])
  console.log('PASS round 2: restored round 1 from disk and saved another link in the same group')

  await reopen()
  await checkPersistedSettings(app, secondSaved)
  await checkDashboard(app, [firstLink.title, secondLink.title])
  console.log('PASS second restart: both rounds’ bookmarks and the RSS feed persisted')

  await reopen(emptyState)
  assert.equal((await (await app.get('/__glance/api/settings')).json()).revision, 0)
  assert.ok((await (await app.get('/')).text()).includes('data-panel-revision="0"'))
  assert.equal((await app.restore(secondSaved, 'https://foreign.example')).status, 403)
  const recovered = await app.restore(secondSaved)
  assert.equal(recovered.status, 200, 'A private backup must restore into a fresh backend')
  assert.deepEqual(await recovered.json(), secondSaved)
  assert.deepEqual(await (await app.restore(firstSaved)).json(), secondSaved, 'An older backup cannot replace newer settings')
  assert.ok((await (await app.get('/')).text()).includes('data-panel-revision="2"'))
  await checkPersistedSettings(app, secondSaved, emptyState)
  await checkDashboard(app, [firstLink.title, secondLink.title])
  console.log('PASS private backup restoration into a fresh backend')
} finally {
  try {
    if (app) await app.close()
  } finally {
    await Promise.all([state, emptyState].map(directory => rm(directory, { recursive: true, force: true })))
  }
}
