import { mkdir, readFile, statfs, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'

const backend = randomUUID()

function recordHeaders(request, source) {
  const document = request.headers.get('acde-document')
  const window = request.headers.get('acde-window')
  console.log('PROBE HEADERS', JSON.stringify({
    source,
    document: document === null ? null : document === '1' ? '1' : 'present',
    windowPresent: window !== null,
    numericWindow: /^\d+$/.test(window ?? ''),
    htmlAccept: request.headers.get('accept')?.includes('text/html') || false,
    documentRequestEnv: process.env.ACDE_DOCUMENT_REQUEST !== undefined,
  }))
}

export default {
  async fetch(request) {
    const path = new URL(request.url).pathname
    if (request.method === 'GET' && (path === '/' || path === '/status.mjs')) {
      const html = path === '/'
      if (html) recordHeaders(request, 'document')
      const file = new URL(html ? '../web/index.html' : '../web/status.mjs', import.meta.url)
      return new Response(await readFile(file), {
        headers: { 'content-type': html ? 'text/html; charset=utf-8' : 'text/javascript; charset=utf-8' },
      })
    }
    if (path === '/storage-report' && request.method === 'POST') {
      console.log('STORAGE PROBE', JSON.stringify(await request.json()))
      return new Response(null, { status: 204 })
    }
    if (path === '/window-report' && request.method === 'POST') {
      const folder = process.env.ACDE_APP_DATA
      const marker = join(folder, 'native-window-probe.txt')
      const event = await request.json()
      const prior = await readFile(marker, 'utf8').catch(() => '')
      if (event.gate === 'primary') await writeFile(marker, backend, { mode: 0o600 })
      const result = { ...event, backend, prior, hostWindow: request.headers.get('acde-window') }
      console.log('WINDOW PROBE', JSON.stringify(result))
      return Response.json(result)
    }
    if (path !== '/storage-status' || request.method !== 'POST')
      return new Response('Not found', { status: 404 })
    recordHeaders(request, 'fetch')

    const folder = process.env.ACDE_APP_DATA
    await mkdir(folder, { recursive: true })
    const marker = join(folder, 'qa-persistence.txt')
    const exists = (await readFile(marker, 'utf8').catch(() => '')) === 'persisted'
    await writeFile(marker, 'persisted', { mode: 0o600 })
    const { type } = await statfs(folder)
    return Response.json({ exists, filesystem: type.toString(16) })
  },
}
