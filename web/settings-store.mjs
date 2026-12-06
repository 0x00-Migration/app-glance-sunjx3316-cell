const filename = 'panel-settings.json'
const localKey = 'glance:panel-settings'

const nativeFiles = import('acde:fs').then(({ fs }) => fs, () => null)

export async function fetchSettings(method = 'GET', settings) {
  const response = await fetch('/__glance/api/settings', method === 'GET' ? undefined : {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(settings),
  })
  const result = await response.json()
  if (!response.ok) throw new Error(result.error || '请求失败，请重试。')
  return result
}

async function readPrivateFile(fs) {
  try {
    return await fs.readText('private', filename)
  } catch (error) {
    if (error.code === 'ENOENT') return null
    throw error
  }
}

export async function syncPanelSettings() {
  const fs = await nativeFiles
  const raw = fs ? (await readPrivateFile(fs))?.text : localStorage.getItem(localKey)
  const saved = raw ? JSON.parse(raw) : null
  const current = await fetchSettings()
  const savedRevision = saved?.revision ?? 0
  if (savedRevision > current.revision) return fetchSettings('POST', saved)
  if (current.revision > savedRevision) await writeSavedSettings(current)
  return current
}

export async function writeSavedSettings(settings) {
  const fs = await nativeFiles
  const contents = JSON.stringify(settings)
  try {
    if (fs) {
      const previous = await readPrivateFile(fs)
      if (previous && JSON.parse(previous.text).revision > settings.revision)
        throw new Error('已存在更新的设置。')
      const options = previous ? { ifVersion: previous.version } : { create: 'new' }
      const result = await fs.writeFile('private', filename, contents, options)
      if (result.inPlace) throw new Error('私有文件无法安全替换。')
    } else {
      const previous = localStorage.getItem(localKey)
      if (previous && JSON.parse(previous).revision > settings.revision)
        throw new Error('已存在更新的设置。')
      localStorage.setItem(localKey, contents)
    }
  } catch {
    throw new Error('持久保存设置失败。请重试后再关闭。')
  }
}
