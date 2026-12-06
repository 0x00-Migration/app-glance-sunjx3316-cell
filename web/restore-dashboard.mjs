import { restoreSavedSettings } from './settings-store.mjs'

try {
  if (await restoreSavedSettings()) {
    const response = await fetch(location.pathname + location.search)
    if (!response.ok) throw new Error('面板加载失败。')
    const page = new DOMParser().parseFromString(await response.text(), 'text/html')
    const content = page.getElementById('page-content')
    if (!content) throw new Error('面板内容缺失。')
    document.getElementById('page-content').replaceChildren(...content.childNodes)
  }
} catch {
  const message = document.createElement('p')
  message.setAttribute('role', 'alert')
  message.textContent = '无法恢复已保存的面板设置，请重新打开 Glance。'
  document.getElementById('page-content').prepend(message)
}
