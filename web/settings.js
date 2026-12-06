import { fetchSettings, syncPanelSettings, writeSavedSettings } from './settings-store.mjs'

(() => {
  'use strict'

  const limit = 24
  const sampleTitle = '内置 RSS 示例'
  const byId = (id) => document.getElementById(id)
  const status = byId('status')
  const error = byId('error')
  const save = byId('save')
  const discard = byId('discard')
  const retry = byId('retry')
  const rssForm = byId('rss-form')
  const bookmarkForm = byId('bookmark-form')
  const sample = byId('sample')
  const rssList = byId('rss-list')
  const bookmarkGroups = byId('bookmark-groups')
  const inputs = [...document.querySelectorAll('form input')]
  let settings
  let changed = false
  let backupPending = false
  let pending = false

  function showError(message = '') {
    error.hidden = !message
    error.textContent = message
  }

  function hasUnaddedFields() {
    return inputs.some((input) => input.value.trim())
  }

  function updateControls() {
    byId('rss-fields').disabled = pending || !settings
    byId('bookmark-fields').disabled = pending || !settings
    save.disabled = pending || !settings || (!changed && !backupPending && !hasUnaddedFields())
    discard.disabled = pending
    retry.disabled = pending
    for (const button of document.querySelectorAll('.remove')) button.disabled = pending
  }

  function row(title, detail) {
    const item = document.createElement('li')
    const heading = document.createElement('strong')
    heading.textContent = title
    item.append(heading)
    if (detail) {
      const description = document.createElement('span')
      description.className = 'detail'
      description.textContent = detail
      item.append(description)
    }
    return item
  }

  function removeButton(label, remove, focus) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'remove'
    button.textContent = '删除'
    button.setAttribute('aria-label', label)
    button.addEventListener('click', () => {
      remove()
      markChanged()
      focus.focus()
    })
    return button
  }

  function render() {
    rssList.textContent = ''
    bookmarkGroups.textContent = ''
    byId('rss-empty').hidden = settings.rss.length !== 0
    byId('bookmarks-empty').hidden = settings.bookmarks.length !== 0
    settings.rss.forEach((feed, index) => {
      const label = feed.url === 'sample' ? '本机示例' : feed.url
      const item = row(feed.title, label)
      item.append(removeButton(
        '删除订阅：' + feed.title, () => settings.rss.splice(index, 1), byId('rss-title')
      ))
      rssList.append(item)
    })
    settings.bookmarks.forEach((group, groupIndex) => {
      const item = row(group.title)
      item.append(removeButton(
        '删除分组：' + group.title, () => settings.bookmarks.splice(groupIndex, 1), byId('group-title')
      ))
      const links = document.createElement('ul')
      links.className = 'group-links'
      group.links.forEach((bookmark, index) => {
        const link = row(bookmark.title, bookmark.url)
        if (group.links.length > 1) {
          link.append(removeButton(
            '删除书签：' + bookmark.title, () => group.links.splice(index, 1), byId('bookmark-title')
          ))
        }
        links.append(link)
      })
      item.append(links)
      bookmarkGroups.append(item)
    })
    updateControls()
  }

  function markChanged() {
    changed = true
    discard.hidden = true
    showError()
    status.textContent = '有未保存的更改。'
    render()
  }

  async function load() {
    pending = true
    status.textContent = '正在读取面板设置…'
    retry.hidden = true
    showError()
    updateControls()
    try {
      settings = await syncPanelSettings()
      status.textContent = '设置已载入。'
      render()
    } catch {
      status.textContent = ''
      showError('读取设置失败，请重试。')
      retry.hidden = false
    } finally {
      pending = false
      updateControls()
    }
  }

  function titleFrom(input) {
    const value = input.value.trim()
    if (!value || Array.from(value).length > 100) {
      showError('名称需包含 1 至 100 个字符。')
      input.focus()
      return ''
    }
    return value
  }

  function urlFrom(input, httpsOnly) {
    const value = input.value.trim()
    const prefix = httpsOnly ? /^https:\/\//i : /^https?:\/\//i
    try {
      const url = new URL(value)
      if (prefix.test(value) && !url.username && !url.password && value.length <= 2048) return value
    } catch {}
    showError(httpsOnly ? '请输入有效的 HTTPS RSS 地址。' : '请输入有效的 HTTP 或 HTTPS 书签网址。')
    input.focus()
    return ''
  }

  function addFeed(title, url) {
    if (settings.rss.some((feed) => feed.url === url)) {
      showError(url === 'sample' ? '已经添加内置示例。' : '已经订阅此 RSS 地址。')
      return false
    }
    if (settings.rss.length >= limit) {
      showError('最多可添加 24 条 RSS 订阅。')
      return false
    }
    settings.rss.push({ title, url })
    return true
  }

  rssForm.addEventListener('submit', (event) => {
    event.preventDefault()
    const title = titleFrom(byId('rss-title'))
    if (!title) return
    const url = urlFrom(byId('rss-url'), true)
    if (!url || !addFeed(title, url)) return
    rssForm.reset()
    markChanged()
    byId('rss-title').focus()
  })

  sample.addEventListener('click', () => {
    if (addFeed(sampleTitle, 'sample')) markChanged()
  })

  bookmarkForm.addEventListener('submit', (event) => {
    event.preventDefault()
    const groupTitle = titleFrom(byId('group-title'))
    if (!groupTitle) return
    const title = titleFrom(byId('bookmark-title'))
    if (!title) return
    const url = urlFrom(byId('bookmark-url'), false)
    if (!url) return
    const group = settings.bookmarks.find((item) => item.title === groupTitle)
    if (group ? group.links.length >= limit : settings.bookmarks.length >= limit) {
      showError(group ? '每组最多可添加 24 条书签。' : '最多可添加 24 个书签分组。')
      return
    }
    if (group) group.links.push({ title, url })
    else settings.bookmarks.push({ title: groupTitle, links: [{ title, url }] })
    bookmarkForm.reset()
    markChanged()
    byId('group-title').focus()
  })

  for (const input of inputs) {
    input.addEventListener('input', () => {
      status.textContent = hasUnaddedFields() ? '有尚未添加的内容。' : changed ? '有未保存的更改。' : '设置已载入。'
      discard.hidden = true
      showError()
      updateControls()
    })
  }

  save.addEventListener('click', async () => {
    if (hasUnaddedFields()) {
      showError('请先添加已填写的 RSS 或书签，或清空相应字段。')
      inputs.find((input) => input.value.trim()).focus()
      return
    }
    pending = true
    discard.hidden = true
    status.textContent = '正在保存…'
    showError()
    updateControls()
    try {
      if (changed) {
        settings = await fetchSettings('PUT', settings)
        changed = false
        backupPending = true
      }
      await writeSavedSettings(settings)
      backupPending = false
      status.textContent = '已保存。'
      render()
    } catch (failure) {
      status.textContent = backupPending ? '设置已应用，持久副本尚未保存。' : '有未保存的更改。'
      showError(failure.message)
    } finally {
      pending = false
      updateControls()
    }
  })

  byId('back').addEventListener('click', (event) => {
    if (!pending && !changed && !backupPending && !hasUnaddedFields()) return
    event.preventDefault()
    if (pending) return
    if (backupPending) {
      showError('请重试保存持久副本后再返回。')
      return
    }
    showError('保存后即可返回，也可以放弃本次更改。')
    discard.hidden = false
    discard.focus()
  })

  discard.addEventListener('click', () => location.assign('/'))
  retry.addEventListener('click', load)
  load()
})()
