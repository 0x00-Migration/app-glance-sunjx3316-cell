const state = {}
const marker = 'qa-persistence.txt'

async function inspect(name, command) {
  try { state[name] = await command() }
  catch (error) { state[name] = String(error) }
}

await inspect('backend', async () => {
  const response = await fetch('/storage-status', { method: 'POST' })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json()
})
await inspect('browser', () => {
  const seen = localStorage.getItem(marker) === 'persisted'
  localStorage.setItem(marker, 'persisted')
  return seen
})
await inspect('private', async () => {
  const { fs } = await import('acde:fs')
  const seen = await fs.readText('private', marker).then(() => true, () => false)
  await fs.writeFile('private', marker, 'persisted')
  return seen
})
await inspect('opfs', async () => {
  const root = await navigator.storage.getDirectory()
  const seen = await root.getFileHandle(marker).then(() => true, () => false)
  const file = await root.getFileHandle(marker, { create: true })
  const writer = await file.createWritable()
  await writer.write('persisted')
  await writer.close()
  return seen
})

await fetch('/storage-report', { method: 'POST', body: JSON.stringify(state) }).catch(() => {})
document.querySelector('#results').textContent = `${JSON.stringify(state, null, 2)}\nPROBE COMPLETE`

const { default: native } = await import('acde:window')
const { open } = await import('acde:open')
const { fs: files } = await import('acde:fs')
const sharedDirectory = 'window-probe-shared'
const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds))
const report = async data => {
  const response = await fetch('/window-report', {
    method: 'POST',
    body: JSON.stringify({ native: native.id, ...data }),
  })
  return response.json()
}
let bus
try {
  bus = new BroadcastChannel('probe-window-channel')
  bus.onmessage = event => {
    void report({ gate: 'message', value: event.data })
  }
} catch {}
window.addEventListener('storage', event => {
  if (event.key === 'native-window-probe-message') void report({ gate: 'storage-event', value: event.newValue })
})

let reportedMode
async function child(mode, owner) {
  if (!mode || mode === reportedMode) return
  reportedMode = mode
  await report({ gate: 'child', mode, owner, broadcast: !!bus })
  bus?.postMessage({ mode, from: native.id })
  if (native.id !== owner) {
    localStorage.setItem('native-window-probe-message', mode + ':' + native.id)
    await files.writeFile('private', sharedDirectory + '/' + mode + '.txt', '' + native.id).catch(() => {})
    await wait(1500)
    await native.close()
  }
}
native.on('request', request => {
  if (request.kind === 'board-window') void child(request.mode, request.owner)
})
const query = new URLSearchParams(location.search)
if (query.has('child')) void child(query.get('child'), Number(query.get('owner')))

document.querySelector('#windows').onclick = async () => {
  await report({ gate: 'primary', broadcast: !!bus })
  await files.mkdir('private', sharedDirectory, { recursive: true }).catch(() => {})
  if (files.watch) {
    await files.watch('private', sharedDirectory, event => {
      void report({ gate: 'filesystem-watch', names: event.changes.map(item => item.path) })
    }).catch(error => report({ gate: 'watch-error', error: String(error) }))
  }
  const size = [850, 670]
  for (const [mode, flags] of [
    ['native-parent-forced', { newWindow: true, parent: native.id }],
    ['native-parent-default', { parent: native.id }],
    ['native-forced', { newWindow: true }],
  ]) {
    const path = '/?child=' + mode + '&owner=' + native.id
    try {
      const opened = await open('probe', { kind: 'board-window', mode, owner: native.id, path }, { ...flags, path, size })
      await report({ gate: 'opened', mode, windowOpened: opened.window, instance: opened.instance })
    } catch (error) { await report({ gate: 'error', mode, error: String(error) }) }
    await wait(5000)
    const response = await files.readText('private', sharedDirectory + '/' + mode + '.txt').catch(() => null)
    await report({ gate: 'filesystem-read', mode, writer: response?.text ?? null })
  }
  try {
    const result = window.open('/?child=standard-popup&owner=' + native.id, '_blank', 'popup,width=850,height=670')
    await report({ gate: 'browser-popup', opened: !!result })
  } catch (error) { await report({ gate: 'error', mode: 'standard-popup', error: String(error) }) }
  await wait(5000)
  document.querySelector('#results').textContent = 'NATIVE WINDOW PROBE FINISHED'
}
