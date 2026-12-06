import { spawn } from 'node:child_process'
import { randomInt, randomUUID } from 'node:crypto'
import { createServer } from 'node:http'
import { mkdir, mkdtemp, readFile, rename, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay } from 'node:timers/promises'
import { defaultSettings, renderGlanceConfig, SettingsError, validateSettings } from './src/config.mjs'

const directory = path.dirname(fileURLToPath(import.meta.url))
const web = path.resolve(directory, '..', 'web')
const publicDir = process.env.GLANCE_WEB_DIR || (process.env.GLANCE_BIN ? path.join(directory, 'web') : web)
const binary = process.env.GLANCE_BIN || path.join(publicDir, 'vendor', process.platform === 'win32' ? 'glance.exe' : 'glance')
const configuredData = process.env.ACDE_APP_DATA || process.env.GLANCE_DATA_DIR
if (!configuredData) throw new Error('Glance needs a private data directory')
const data = path.resolve(configuredData)
const statePath = path.join(data, 'settings.json')
const native = Boolean(process.env.ACDE_APP_SOCKETS)
const port = Number(process.env.PORT || 4194)

const feedXml = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<title>Glance 本机订阅示例</title><link>https://github.com/glanceapp/glance</link>
<description>由安装包提供，可离线验收。</description>
<item><title>本机 RSS 验收示例</title><link>https://github.com/glanceapp/glance/releases/tag/v0.8.8</link>
<description>这是安装包提供的本地测试条目。</description><guid isPermaLink="false">dopame-glance-sample</guid></item>
</channel></rss>`

const settingsFiles = new Map([
  ['/__glance/settings', ['settings.html', 'text/html; charset=utf-8']],
  ['/__glance/settings.js', ['settings.js', 'text/javascript; charset=utf-8']],
  ['/settings.js', ['settings.js', 'text/javascript; charset=utf-8']],
  ['/settings-store.mjs', ['settings-store.mjs', 'text/javascript; charset=utf-8']],
  ['/restore-dashboard.mjs', ['restore-dashboard.mjs', 'text/javascript; charset=utf-8']],
  ['/__glance/settings.css', ['settings.css', 'text/css; charset=utf-8']],
  ['/__glance/font.otf', ['vendor/glance-cjk.otf', 'font/otf']],
])
const settingsLink = '<a class="nav-item" href="/__glance/settings"><span class="nav-item-text">编辑面板</span></a>'
const fontStyles = `@font-face{
  font-family:"Glance CJK";
  src:url("/__glance/font.otf") format("opentype");
  font-display:swap;
  unicode-range:U+2E80-303F,U+31C0-31EF,U+3400-4DBF,U+4E00-9FFF,U+F900-FAFF,U+FF00-FFEF
}
html body,html body :is(button,input,select,textarea){font-family:system-ui,"Glance CJK",sans-serif}`
const dashboardStyles = `<link rel="stylesheet" href="/__glance/font.css"><style>
  #page .page-loading-container, .theme-picker { display: none; }
  .body-content > .header-container { display: block; }
  .body-content > .mobile-navigation, .body-content > .mobile-navigation-offset { display: none; }
  @media (max-width: 480px) {
    .body-content > .header-container { --header-items-gap: 1.5rem; }
    .header-container .logo { display: none; }
  }
</style><script type="module" src="/restore-dashboard.mjs"></script>`

let settings
let active
let pending = Promise.resolve()
const workers = new Set()

function json(res, status, value) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' })
  res.end(JSON.stringify(value))
}

async function requestSettings(req) {
  const chunks = []
  let length = 0
  for await (const chunk of req) {
    length += chunk.length
    if (length > 256_000) throw new SettingsError('设置内容过大。')
    chunks.push(chunk)
  }
  let value
  try {
    value = JSON.parse(Buffer.concat(chunks).toString('utf8'))
  } catch {
    throw new SettingsError('设置不是有效的 JSON。')
  }
  return validateSettings(value)
}

function encodeConfig(value) {
  // Glance accepts JSON as YAML. Escape dollar signs so labels and URLs cannot
  // invoke Glance's config-time environment interpolation.
  return JSON.stringify(value, null, 2).replaceAll('$', '\\u0024')
}

async function stopWorker(worker) {
  if (worker.stopped) return worker.stopped
  worker.stopped = (async () => {
    if (worker.child && !worker.exit) {
      worker.child.kill('SIGTERM')
      await worker.done
    }
    workers.delete(worker)
    await rm(worker.dir, { recursive: true, force: true })
  })()
  return worker.stopped
}

function retire(worker) {
  if (!worker) return
  worker.retired = true
  if (!worker.requests) void stopWorker(worker).catch(() => {})
}

async function makeWorker(value) {
  const dir = await mkdtemp(path.join(data, 'glance-run-'))
  const worker = { dir, requests: 0, retired: false }
  workers.add(worker)
  try {
    const assets = path.join(dir, 'assets')
    const configPath = path.join(dir, 'glance.yml')
    const instance = randomUUID()
    await mkdir(assets)
    await writeFile(path.join(assets, 'sample.xml'), feedXml)
    await writeFile(path.join(assets, 'instance.txt'), instance)

    // acdev virtualizes JavaScript listeners, including port zero. The Go
    // executable binds its own real loopback port; confirm that worker's
    // unique asset before routing traffic to it.
    const upstreamPort = randomInt(20000, 49000)
    worker.url = `http://127.0.0.1:${upstreamPort}`
    await writeFile(configPath, encodeConfig(renderGlanceConfig(value, { port: upstreamPort, assetsDir: assets })))

    const child = spawn(binary, ['--config', configPath], { cwd: dir, windowsHide: true, stdio: ['ignore', 'ignore', 'pipe'] })
    worker.child = child
    let diagnostics = ''
    child.stderr.setEncoding('utf8')
    child.stderr.on('data', line => { diagnostics = (diagnostics + line).slice(-1500) })
    worker.done = new Promise(resolve => {
      child.once('error', error => { worker.exit = error.message; resolve() })
      child.once('close', (code, signal) => { worker.exit = signal || String(code); resolve() })
    })
    for (let attempt = 0; attempt < 70 && !worker.exit; attempt++) {
      try {
        const response = await fetch(worker.url + '/assets/instance.txt', { signal: AbortSignal.timeout(400) })
        if (response.ok && await response.text() === instance) return worker
      } catch {}
      await delay(100)
    }
    const bindConflict = /address already in use|only one usage of each socket address/i.test(diagnostics)
    if (!bindConflict) console.error('Glance worker failed to start:', worker.exit || 'timed out', diagnostics)
    throw Object.assign(new Error('Glance 未能加载新配置。'), { code: bindConflict ? 'EADDRINUSE' : undefined })
  } catch (error) {
    await stopWorker(worker)
    throw error
  }
}

async function launchWorker(value) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await makeWorker(value)
    } catch (error) {
      if (error.code !== 'EADDRINUSE' || attempt === 3) throw error
    }
  }
}

async function replaceSettings(next) {
  let replacement
  try {
    replacement = await launchWorker(next)
    const pendingPath = path.join(replacement.dir, 'settings.json')
    await writeFile(pendingPath, JSON.stringify(next, null, 2) + '\n', { mode: 0o600 })
    await rename(pendingPath, statePath)
  } catch (error) {
    retire(replacement)
    throw error
  }
  const previous = active
  settings = next
  active = replacement
  retire(previous)
}

async function updateSettings(candidate, restore, res) {
  if (restore) {
    if (candidate.revision > settings.revision) await replaceSettings(candidate)
  } else {
    if (candidate.revision !== settings.revision) {
      json(res, 409, { error: '另一窗口已保存更新。请重新打开编辑面板后再修改。' })
      return
    }
    await replaceSettings({ ...candidate, revision: candidate.revision + 1 })
  }
  json(res, 200, settings)
}

function isSameOrigin(req) {
  const origin = req.headers.origin
  if (native) return origin === 'http://acde.local' || origin === 'http://localhost'
  return origin === `http://127.0.0.1:${server.address().port}` ||
    origin === `http://localhost:${server.address().port}`
}

async function readSettings() {
  try {
    return validateSettings(JSON.parse(await readFile(statePath, 'utf8')))
  } catch (error) {
    if (error.code === 'ENOENT') return defaultSettings()
    throw error
  }
}

async function dashboard(worker, slug, revision) {
  const [shell, fragment] = await Promise.all([
    fetch(worker.url + '/' + slug, { signal: AbortSignal.timeout(5500) }),
    fetch(worker.url + '/api/pages/' + slug + '/content/', { signal: AbortSignal.timeout(6500) }),
  ])
  if (!shell.ok || !fragment.ok) throw new Error('Glance 面板暂时无法显示。')
  const [html, content] = await Promise.all([shell.text(), fragment.text()])
  const placeholder = '<div class="page-content" id="page-content"></div>'
  if (!html.includes(placeholder)) throw new Error('Glance 面板结构与此版本不匹配。')
  return html
    .replace(/<script type="module"[^>]*><\/script>/g, '')
    .replace(placeholder, () => `<div class="page-content" id="page-content" data-panel-revision="${revision}">${content}</div>`)
    .replace('class="page" id="page" aria-live="polite" aria-busy="true"', 'class="page content-ready" id="page" aria-live="polite" aria-busy="false"')
    .replace(/<title>[^<]*<\/title>/, '<title>Glance</title>')
    .replace(/(<nav class="desktop-navigation[^"]*"[^>]*>)([\s\S]*?)(<\/nav>)/,
      (_, start, items, end) => start.replace('<nav ', '<nav aria-label="面板管理" ') + items + settingsLink + end)
    .replace('</head>', dashboardStyles + '</head>')
}

async function handle(req, res) {
  const { pathname, search } = new URL(req.url, 'http://acde.local')
  if (req.method === 'GET' && pathname === '/__glance/font.css') {
    res.writeHead(200, { 'Content-Type': 'text/css; charset=utf-8' })
    return res.end(fontStyles)
  }
  const file = settingsFiles.get(pathname)
  if (req.method === 'GET' && file) {
    const bytes = await readFile(path.join(publicDir, file[0]))
    res.writeHead(200, { 'Content-Type': file[1], 'X-Content-Type-Options': 'nosniff' })
    return res.end(bytes)
  }
  await ready
  if (pathname === '/__glance/api/settings') {
    if (req.method === 'GET') return json(res, 200, settings)
    if (!['PUT', 'POST'].includes(req.method)) return json(res, 405, { error: '此操作不支持该请求。' })
    if (!isSameOrigin(req)) return json(res, 403, { error: '请从 Glance 应用窗口保存。' })
    const candidate = await requestSettings(req)
    const change = pending.then(() => updateSettings(candidate, req.method === 'POST', res))
    pending = change.catch(() => {})
    return change
  }
  if (req.method !== 'GET') return json(res, 405, { error: '不支持该请求。' })
  const worker = active
  worker.requests++
  try {
    if (['/', '/home', '/feeds'].includes(pathname)) {
      const slug = pathname === '/feeds' ? 'feeds' : 'home'
      const html = await dashboard(worker, slug, settings.revision)
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' })
      return res.end(html)
    }
    if (!/^\/(?:static\/|manifest\.json$|favicon\.ico$)/.test(pathname)) {
      return json(res, 404, { error: '页面不存在。' })
    }
    const upstream = await fetch(worker.url + pathname + search, { signal: AbortSignal.timeout(5000) })
    const bytes = Buffer.from(await upstream.arrayBuffer())
    res.writeHead(upstream.status, {
      'Content-Type': upstream.headers.get('content-type') || 'application/octet-stream',
      'Cache-Control': upstream.headers.get('cache-control') || 'no-cache',
    })
    res.end(bytes)
  } finally {
    worker.requests--
    if (worker.retired && !worker.requests) retire(worker)
  }
}

const server = createServer((req, res) => {
  handle(req, res).catch(error => {
    if (!res.headersSent) json(res, error instanceof SettingsError ? 400 : 503, { error: error.message })
    else res.destroy()
  })
})
await mkdir(data, { recursive: true, mode: 0o700 })
const ready = (async () => {
  settings = await readSettings()
  active = await launchWorker(settings)
})()
ready.catch(() => {})
server.listen(port, '127.0.0.1', () => {
  console.log(`Glance adapter listening at http://127.0.0.1:${server.address().port}`)
})
let stopping = false
async function stop() {
  if (stopping) return
  stopping = true
  server.close()
  await Promise.allSettled([...workers].map(stopWorker))
  process.exit()
}
process.once('SIGTERM', stop)
process.once('SIGINT', stop)
