import { syncPanelSettings } from './settings-store.mjs'

const dashboard = document.getElementById('page-content')

try {
  const settings = await syncPanelSettings()
  if (settings.revision > Number(dashboard.dataset.panelRevision)) {
    const response = await fetch(location.pathname + location.search)
    if (!response.ok) throw new Error('面板加载失败。')
    const page = new DOMParser().parseFromString(await response.text(), 'text/html')
    const content = page.getElementById('page-content')
    if (!content) throw new Error('面板内容缺失。')
    dashboard.replaceChildren(...content.childNodes)
  }
} catch {
  const message = document.createElement('p')
  message.setAttribute('role', 'alert')
  message.textContent = '无法恢复已保存的面板设置，请重新打开 Glance。'
  dashboard.prepend(message)
}
