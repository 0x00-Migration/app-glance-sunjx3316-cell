import assert from 'node:assert/strict'
import { mkdir, readFile, rename, stat, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { prepareEngine } from '../../candidate/desktop/runtime/engine-install.mjs'

const directory = process.argv[2]
const archive = path.join(directory, 'web', 'puter-runtime.tgz')
const manifest = `${archive}.sha256`
const legacyManifest = `${manifest}.legacy-benchmark`
const data = path.join(directory, 'profile')
const digest = (await readFile(manifest, 'utf8')).trim()
const destination = path.join(data, 'engines', digest)
const entry = path.join(destination, 'desktop', 'runtime', 'main.cjs')
await mkdir(path.dirname(entry), { recursive: true })
await writeFile(entry, '')

async function measure() {
  const start = performance.now()
  assert.equal(await prepareEngine(archive, data, () => assert.fail('Benchmark has an installed engine')), destination)
  return performance.now() - start
}

const before = []
const after = []
for (let round = 0; round < 5; round++) {
  await rename(manifest, legacyManifest)
  try { before.push(await measure()) }
  finally { await rename(legacyManifest, manifest) }
  after.push(await measure())
}

function median(values) {
  return [...values].sort((a, b) => a - b)[Math.floor(values.length / 2)].toFixed(2)
}
console.log(`Puter runtime archive: ${(await stat(archive)).size} bytes`)
console.log(`Puter warm engine selection (median of 5, actual payload): ${median(before)} ms archive scan vs ${median(after)} ms verified cache`)
