import { expect, test } from 'acdev/test'

async function navigation(action: () => Promise<unknown>) {
  try {
    await action()
  } catch (error) {
    if (!(error instanceof Error) || !error.message.includes('the page went away')) throw error
  }
}

test('uses the original Glance pages and configures feeds and bookmarks in Dopame', async ({ app }) => {
  const menu = app!.getByRole('navigation', { name: '面板管理', exact: true })
  await app!.getByRole('link', { name: 'Glance 官方项目', exact: true }).waitFor({ timeout: 35000 })
  await navigation(() => menu.getByRole('link', { name: '编辑面板', exact: true }).click())
  await app!.getByRole('button', { name: '使用内置示例', exact: true }).click({ timeout: 25000 })

  await app!.getByLabel('分组名称', { exact: true }).fill('原生资料')
  await app!.getByLabel('书签名称', { exact: true }).fill('原生书签')
  await app!.getByLabel('书签网址', { exact: true }).fill('https://example.org/native')
  await app!.getByRole('button', { name: '添加书签组', exact: true }).click()
  await app!.getByRole('button', { name: '保存面板', exact: true }).click()
  await expect(app!.getByRole('status')).toHaveText('已保存。', { timeout: 20000 })

  await navigation(() => app!.getByRole('link', { name: '返回面板', exact: true }).click())
  await app!.getByRole('link', { name: '原生书签', exact: true }).waitFor({ timeout: 30000 })
  await navigation(() => menu.getByRole('link', { name: '订阅', exact: true }).click())
  await app!.getByRole('link', { name: '本机 RSS 验收示例', exact: true }).waitFor({ timeout: 30000 })
  await app!.screenshot({ path: '.acde/native-rss.png' })
})
