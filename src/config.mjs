import { isIP } from 'node:net'

export class SettingsError extends Error {}

export function defaultSettings() {
  return {
    revision: 0,
    rss: [],
    bookmarks: [{
      title: 'Glance',
      links: [{ title: 'Glance 官方项目', url: 'https://github.com/glanceapp/glance' }],
    }],
  }
}

function list(value, label, minimum = 0) {
  if (!Array.isArray(value) || value.length < minimum || value.length > 24) {
    throw new SettingsError(`${label}需包含 ${minimum}–24 项。`)
  }
  return value
}

function title(value) {
  if (typeof value !== 'string' || !value.trim() || value.trim().length > 100) {
    throw new SettingsError('名称需包含 1–100 个字符。')
  }
  return value.trim()
}

function address(value, isFeed = false) {
  if (isFeed && value === 'sample') return value
  let url
  try {
    if (typeof value !== 'string' || value.length > 2048) throw new Error()
    url = new URL(value)
  } catch {
    throw new SettingsError('请输入完整的网址。')
  }
  const protocols = isFeed ? ['https:'] : ['https:', 'http:']
  if (!protocols.includes(url.protocol) || url.username || url.password) {
    throw new SettingsError(isFeed ? 'RSS 地址须为不含账号密码的 HTTPS 网址。' : '书签须为不含账号密码的 HTTP 或 HTTPS 网址。')
  }
  if (isFeed && (isIP(url.hostname.replace(/^\[|\]$/g, '')) ||
      !url.hostname.includes('.') || /\.(local|localhost)\.?$/i.test(url.hostname))) {
    throw new SettingsError('RSS 地址需使用公网域名，也可使用随应用提供的内置示例。')
  }
  return url.href
}

export function validateSettings(value) {
  if (!value || !Number.isSafeInteger(value.revision) || value.revision < 0 ||
      value.revision >= Number.MAX_SAFE_INTEGER) {
    throw new SettingsError('设置版本无效，请重新打开编辑面板。')
  }
  return {
    revision: value.revision,
    rss: list(value.rss, 'RSS 订阅').map(feed => ({
      title: title(feed?.title),
      url: address(feed?.url, true),
    })),
    bookmarks: list(value.bookmarks, '书签分组').map(group => ({
      title: title(group?.title),
      links: list(group?.links, '组内书签', 1).map(link => ({
        title: title(link?.title),
        url: address(link?.url),
      })),
    })),
  }
}

export function renderGlanceConfig(settings, { port, assetsDir }) {
  const feeds = settings.rss.map(feed => ({
    title: feed.title,
    url: feed.url === 'sample' ? `http://127.0.0.1:${port}/assets/sample.xml` : feed.url,
  }))
  const page = (name, slug, widgets) => ({ name, slug, columns: [{ size: 'full', widgets }] })
  return {
    server: { host: '127.0.0.1', port, 'assets-path': assetsDir },
    pages: [
      page('首页', 'home', settings.bookmarks.length
        ? [{ type: 'bookmarks', title: '书签', groups: settings.bookmarks }]
        : [{ type: 'html', title: '书签', source: '<p>从编辑面板添加一个书签组。</p>' }]),
      page('订阅', 'feeds', feeds.length
        ? [{ type: 'rss', title: 'RSS 订阅', feeds }]
        : [{ type: 'html', title: 'RSS 订阅', source: '<p>从编辑面板添加订阅，或使用内置示例离线体验。</p>' }]),
    ],
  }
}
