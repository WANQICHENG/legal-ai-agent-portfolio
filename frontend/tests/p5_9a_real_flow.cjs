// Real local acceptance only: no request interception, fixtures or stored credentials.
// Requires an isolated Playwright installation and DEMO_USERNAME/DEMO_PASSWORD.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const base = process.env.DEMO_URL || 'http://127.0.0.1:5173'
const sample = `合成演示 SaaS 服务合同（不含真实用户数据）
甲方：示例采购企业。乙方：示例软件服务企业。
第一条 服务范围：乙方向甲方提供在线项目协作软件及技术支持，账号数量为二十个。数据归甲方所有。
第二条 服务期限：自2026年9月1日至2027年8月31日。到期自动续约一年，甲方需提前六十日书面通知不续约。
第三条 费用：年服务费人民币12000元，签署后十日一次性支付。逾期五日乙方可以暂停服务，无须另行通知。
第四条 服务水平：乙方尽合理努力保持服务可用，未约定可用率、故障恢复期限或服务补偿。
第五条 数据保护：双方对业务数据保密。乙方可委托第三方处理数据，应采取必要安全措施，发生泄露时及时告知甲方。
第六条 终止：甲方提前终止不退还已支付费用，乙方可提前十五日通知终止。终止后三日内甲方应自行导出数据，之后乙方可删除。
第七条 责任：乙方承担的赔偿以最近一个月服务费为限。双方故意或重大过失造成的损失不适用此限额。
第八条 争议：协商不成提交被告住所地有管辖权的人民法院。适用中华人民共和国法律。
此文本仅用于本地真实接口与界面测试，不是法律建议或真实交易合同。`
async function main() {
  assert.ok(process.env.DEMO_USERNAME && process.env.DEMO_PASSWORD, 'Supply test credentials in process environment')
  const browser = await chromium.launch({ headless: true })
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
    page.setDefaultTimeout(30000)
    page.on('response', r => { if (['/api/review-types', '/api/review-options'].includes(new URL(r.url()).pathname)) console.log('REVIEW_CONFIGURATION HTTP', r.status()) })
    await page.goto(base)
    await page.getByTestId('start-review').click()
    await page.waitForURL(url => url.pathname === '/login')
    await page.getByPlaceholder('请输入用户名').fill(process.env.DEMO_USERNAME)
    await page.locator('input[autocomplete="current-password"]').fill(process.env.DEMO_PASSWORD)
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await page.waitForURL('**/documents/upload')
    console.log('REAL_LOGIN PASS')
    await page.locator('input[value="saas_contract_review"]').check()
    await page.locator('input[value="comprehensive"]').first().check()
    await page.locator('input[type="file"]').setInputFiles({ name: 'P5.9A-合成SaaS演示合同.txt', mimeType: 'text/plain', buffer: Buffer.from(sample) })
    const uploadResponse = page.waitForResponse(r => r.url().endsWith('/api/documents/upload') && r.request().method() === 'POST')
    await page.locator('.submit-review-button').click()
    const upload = await uploadResponse
    console.log('REAL_UPLOAD HTTP', upload.status())
    assert.equal(upload.status(), 200)
    await page.waitForURL(/\/tasks\//)
    console.log('TASK_PATH', new URL(page.url()).pathname)
    // Wait on the real task response, without recording contract/model payloads.
    const deadline = Date.now() + 420000
    while (Date.now() < deadline) {
      const state = await page.evaluate(async () => {
        const id = location.pathname.split('/').pop()
        const r = await fetch('/api/tasks/' + id, { headers: { Authorization: 'Bearer ' + localStorage.getItem('legal_ai_token') } })
        const body = await r.json()
        return { http: r.status, status: body.data?.status }
      })
      if (state.status === 'FAILED') throw new Error('Real task FAILED; inspect sanitized service diagnostics')
      if (state.status === 'SUCCESS') break
      await page.waitForTimeout(5000)
    }
    await page.getByTestId('overall-risk').waitFor({ timeout: 20000 })
    console.log('REAL_REPORT PASS')
    await page.locator('.risk-item').first().getByRole('button', { name: '继续询问', exact: true }).click()
    await page.getByRole('button', { name: '创建会话并进入', exact: true }).click()
    await page.waitForURL(/\/conversations\//)
    console.log('CONVERSATION_PATH', new URL(page.url()).pathname)
    for (const [index, question] of ['请解释这份合同自动续期条款对甲方的风险，并指出合同依据。', '如果我是甲方，如何调整刚才提到的续期通知期限？请结合本合同继续说明。'].entries()) {
      await page.locator('#follow-up-message').fill(question)
      const response = page.waitForResponse(r => /\/api\/conversations\/[^/]+\/messages$/.test(r.url()) && r.request().method() === 'POST', { timeout: 240000 })
      await page.getByRole('button', { name: '发送', exact: true }).click()
      const result = await response
      console.log('REAL_ROUND', index + 1, 'HTTP', result.status())
      assert.equal(result.status(), 200)
      const payload = await result.json()
      assert.equal(payload.data.assistantTurn.status, 'COMPLETED')
      assert.equal(payload.data.assistantTurn.role, 'ASSISTANT')
      console.log('ASSISTANT_RUN_ID', payload.data.assistantTurn.agentRunId)
      await page.locator('#follow-up-message:enabled').waitFor({ timeout: 15000 })
    }
    await page.reload()
    await page.locator('#follow-up-message:enabled').waitFor()
    const history = await page.evaluate(async () => {
      const id = location.pathname.split('/').pop()
      const r = await fetch('/api/conversations/' + id + '/messages', { headers: { Authorization: 'Bearer ' + localStorage.getItem('legal_ai_token') } })
      const b = await r.json()
      return b.data.map(t => ({ role: t.role, status: t.status, sequence: t.sequenceNumber }))
    })
    assert.equal(history.filter(t => t.role === 'ASSISTANT' && t.status === 'COMPLETED').length, 2)
    assert.equal(history.filter(t => t.role === 'USER' && t.status === 'COMPLETED').length, 2)
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
      await page.setViewportSize(viewport)
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Horizontal overflow')
    }
    console.log('REAL_TWO_ROUND_HISTORY PASS', JSON.stringify(history))
  } finally { await browser.close() }
}
main().catch(error => { console.error('REAL_ACCEPTANCE BLOCKED', error.message); process.exitCode = 1 })
