import { mkdir, readFile, statfs, writeFile } from 'node:fs/promises'
import { join } from 'node:path'

export default {
  async fetch(request) {
    const path = new URL(request.url).pathname
    if (request.method === 'GET' && (path === '/' || path === '/status.mjs')) {
      const html = path === '/'
      const file = new URL(html ? '../web/index.html' : '../web/status.mjs', import.meta.url)
      return new Response(await readFile(file), {
        headers: { 'content-type': html ? 'text/html; charset=utf-8' : 'text/javascript; charset=utf-8' },
      })
    }
    if (path === '/storage-report' && request.method === 'POST') {
      console.log('STORAGE PROBE', JSON.stringify(await request.json()))
      return new Response(null, { status: 204 })
    }
    if (path !== '/storage-status' || request.method !== 'POST')
      return new Response('Not found', { status: 404 })

    const folder = process.env.ACDE_APP_DATA
    await mkdir(folder, { recursive: true })
    const marker = join(folder, 'qa-persistence.txt')
    const exists = (await readFile(marker, 'utf8').catch(() => '')) === 'persisted'
    await writeFile(marker, 'persisted', { mode: 0o600 })
    const { type } = await statfs(folder)
    return Response.json({ exists, filesystem: type.toString(16) })
  },
}
