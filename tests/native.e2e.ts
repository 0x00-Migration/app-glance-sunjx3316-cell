import { expect, test } from 'acdev/test'

async function navigation(action: () => Promise<unknown>) {
  try {
    await action()
  } catch (error) {
    if (!(error instanceof Error) || !error.message.includes('the page went away')) throw error
  }
}

test('runs both native dashboard rounds at the default Dopame window size', { size: [800, 600] }, async ({ app: window }) => {
  if (!window) throw new Error('Glance native window did not open')
  const app = window

  const menu = app.getByRole('navigation', { name: '面板管理', exact: true })
  const link = (name: string) => app.getByRole('link', { name, exact: true })
  const button = (name: string) => app.getByRole('button', { name, exact: true })
  const status = app.getByRole('status')
  const group = '原生资料'
  const firstBookmark = '原生书签'
  const secondBookmark = '复测书签'
  const savedFeed = button('删除订阅：内置 RSS 示例')

  async function openSettings() {
    await navigation(() => menu.getByRole('link', { name: '编辑面板', exact: true }).click())
    await expect(status).toHaveText('设置已载入。', { timeout: 25000 })
  }

  async function addBookmark(name: string, url: string) {
    await expect(button('添加书签组')).toBeInViewport()
    await app.getByLabel('分组名称', { exact: true }).fill(group)
    await app.getByLabel('书签名称', { exact: true }).fill(name)
    await app.getByLabel('书签网址', { exact: true }).fill(url)
    await button('添加书签组').click()
  }

  async function saveAndReturn() {
    await button('保存面板').click()
    await expect(status).toHaveText('已保存。', { timeout: 20000 })
    await navigation(() => link('返回面板').click())
    await link('Glance 官方项目').waitFor({ timeout: 30000 })
  }

  async function showFeed() {
    await navigation(() => menu.getByRole('link', { name: '订阅', exact: true }).click())
    await link('本机 RSS 验收示例').waitFor({ timeout: 30000 })
  }

  async function returnHome() {
    await navigation(() => menu.getByRole('link', { name: '首页', exact: true }).click())
    await link('Glance 官方项目').waitFor({ timeout: 30000 })
  }

  await link('Glance 官方项目').waitFor({ timeout: 35000 })
  for (const name of ['首页', '订阅', '编辑面板']) {
    await expect(menu.getByRole('link', { name, exact: true })).toBeInViewport()
  }
  await openSettings()
  await expect(savedFeed).toHaveCount(0, { timeout: 25000 })
  await button('使用内置示例').click()
  await saveAndReturn()
  await showFeed()
  await returnHome()
  await openSettings()
  await addBookmark(firstBookmark, 'https://example.org/native')
  await saveAndReturn()
  await link(firstBookmark).waitFor({ timeout: 30000 })
  await showFeed()
  await app.screenshot({ path: '.acde/native-round-1-rss.png' })
  await returnHome()
  await link(firstBookmark).waitFor({ timeout: 30000 })
  console.log('PASS native round 1: configured the feed and a bookmark group')

  await showFeed()
  await returnHome()
  await openSettings()
  await savedFeed.waitFor({ timeout: 25000 })
  await button('删除分组：' + group).waitFor({ timeout: 25000 })
  await savedFeed.click()
  await button('使用内置示例').click()
  await saveAndReturn()
  await showFeed()
  await returnHome()
  await openSettings()
  await addBookmark(secondBookmark, 'https://example.org/native-retest')
  await saveAndReturn()
  await link(firstBookmark).waitFor({ timeout: 30000 })
  await link(secondBookmark).waitFor({ timeout: 30000 })
  await app.screenshot({ path: '.acde/native-round-2-bookmarks.png' })
  await showFeed()
  await app.screenshot({ path: '.acde/native-round-2-rss.png' })
  await returnHome()
  await link(firstBookmark).waitFor({ timeout: 30000 })
  await link(secondBookmark).waitFor({ timeout: 30000 })
  console.log('PASS native round 2: retained the saved feed and added a second link to the same group')
})
