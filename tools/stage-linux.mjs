import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { chmod, copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

const release = 'v0.8.8'
const name = 'glance-linux-amd64.tar.gz'
const sha256 = '396b1ee30337afd5cac8d2e744dd449674d9691156536363096c1b92d96b291b'
const scratch = await mkdtemp(path.join(tmpdir(), 'glance-release-'))
const archive = path.join(scratch, name)
try {
  execFileSync('curl', ['--fail', '--silent', '--show-error', '--location', '--http1.1', '--retry', '4',
    '--retry-all-errors', '--max-time', '35',
    'https://github.com/glanceapp/glance/releases/download/' + release + '/' + name, '--output', archive], { stdio: 'inherit' })
  const digest = createHash('sha256').update(await readFile(archive)).digest('hex')
  if (digest !== sha256) throw new Error('Glance release SHA-256 mismatch')

  const target = path.resolve('web/vendor')
  const file = path.join(target, 'glance')
  await mkdir(target, { recursive: true })
  const binary = execFileSync('tar', ['-xOf', archive, 'glance'], { maxBuffer: 32 * 1024 * 1024 })
  await writeFile(file, binary)
  await chmod(file, 0o755)
  await copyFile('LICENSE', path.join(target, 'LICENSE'))
  const font = path.join(target, 'glance-cjk.otf')
  await copyFile('assets/unifont-17.0.05.otf', font)
  const fontHash = createHash('sha256').update(await readFile(font)).digest('hex')
  if (fontHash !== '85701ab9b1e251ee16f4df00b13f22eac311d72b7dab427a7d975fe7f5064702') {
    throw new Error('GNU Unifont SHA-256 mismatch')
  }
  await copyFile('licenses/UNIFONT-LICENSE.txt', path.join(target, 'UNIFONT-LICENSE.txt'))
  await writeFile(path.join(target, 'SOURCE.txt'),
    'Glance v0.8.8 corresponding source: https://github.com/glanceapp/glance/tree/53aec7f392ca72143870dcb45526ec7c80a68f32\n')
  if (process.platform === 'linux' && process.arch === 'x64') {
    const actual = execFileSync(file, ['--version'], { encoding: 'utf8' }).trim()
    if (actual !== release) throw new Error('Unexpected Glance version: ' + actual)
  }
  console.log('Staged the verified Linux x86-64 Glance ' + release + ' executable')
} finally {
  await rm(scratch, { recursive: true, force: true })
}
