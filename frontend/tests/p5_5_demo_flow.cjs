// Desktop-only P5.5 acceptance. Reuses P5.4 fixtures and assertions unchanged.
// P5.4's independent mobile zoom failure remains documented, not waived in that suite.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { chromium } = require('playwright')
const { run } = require('./p5_4_trust_flow.cjs')
const output = process.env.P55_SCREENSHOTS
async function capture(page, name) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
  if (output) {
    fs.mkdirSync(output, { recursive: true })
    await page.screenshot({ path: `${output}/${page.viewportSize().width}-${name}.png`, fullPage: true })
  }
}
async function beforeUpload(page, base) {
  await page.goto(base)
  await page.evaluate(() => localStorage.removeItem('legal_ai_token'))
  await page.getByRole('heading', { name: /读懂合同风险/ }).waitFor()
  await capture(page, 'landing')
  await page.getByTestId('start-review').click()
  await page.waitForURL(/\/login\?redirect=/)
  assert.equal(new URL(page.url()).searchParams.get('redirect'), '/documents/upload')
  // Synthetic rejected login proves error text does not leak the provider payload.
  await page.route('**/api/auth/login', route => route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ message: 'SERVER_TRACE_SENTINEL' }) }))
  await page.getByPlaceholder('请输入用户名').fill('synthetic-demo-user')
  await page.locator('input[autocomplete="current-password"]').fill('synthetic-test-only')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await page.getByText('登录暂不可用，请确认账号信息或稍后重试。', { exact: true }).first().waitFor()
  assert.equal(await page.getByText('SERVER_TRACE_SENTINEL').count(), 0)
  await page.getByRole('link', { name: '← 返回产品首页' }).click()
  await page.evaluate(() => localStorage.setItem('legal_ai_token', 'synthetic-ui-session'))
  await page.getByTestId('start-review').click()
  await page.waitForURL(/\/documents\/upload$/)
  await page.getByText('SaaS 服务合同审查', { exact: false }).first().waitFor()
  assert.equal(await page.getByRole('button', { name: '开始合同审查' }).isDisabled(), true)
}
async function report(page) {
  const highlights = page.locator('[data-highlight-index]')
  assert.equal(await highlights.count(), 3)
  for (let i = 0; i < 3; i++) assert.match(await highlights.nth(i).textContent(), new RegExp(`第 ${i + 1} 条`))
  await page.getByRole('button', { name: /^高风险/ }).click()
  await highlights.nth(2).click()
  assert.equal(await page.locator('.risk-item').count(), 5)
  const finding = page.locator('[data-finding-index="2"]')
  assert.equal(await finding.evaluate(element => element.open), true)
  assert.equal(await finding.locator(':scope > summary').evaluate(element => element === document.activeElement), true)
  assert.equal(await page.getByTestId('overall-risk').textContent(), '低风险')
  await capture(page, 'report-highlights')
  for (const [label, id] of [['如何修改这个条款？', 'revision'], ['买方需要关注哪些风险？', 'buyer']]) {
    await page.getByRole('button', { name: new RegExp(label.replace('？', '\\?') + '|'+label) }).click()
    await page.waitForURL(new RegExp(`topic=${id}`))
    await page.getByText(`阅读主题：${label}（尚未发送）`, { exact: false }).waitFor()
    await page.getByText('合成历史问题', { exact: true }).waitFor()
    await capture(page, `reading-${id}`)
    await page.getByRole('button', { name: '← 返回审查' }).click()
    await page.getByText('风险总览', { exact: true }).waitFor()
  }
}
;(async () => {
  const browser = await chromium.launch({ headless: true })
  try {
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
      await run(browser, viewport, { beforeUpload, report })
      console.log(`${viewport.width}x${viewport.height}: P5.5 landing/auth-boundary/highlight-navigation/reading-shortcuts PASS; real model calls 0`)
    }
  } finally { await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
