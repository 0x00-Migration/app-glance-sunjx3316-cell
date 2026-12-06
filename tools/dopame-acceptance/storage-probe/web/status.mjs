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
