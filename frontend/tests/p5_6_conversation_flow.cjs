// Real frontend POST code against deterministic API fixtures. Never contacts an Agent/model.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { chromium } = require('playwright')
const base = process.env.P56_BASE_URL || 'http://127.0.0.1:5173'
const output = process.env.P56_SCREENSHOTS
const report = {
  summary: '合成合同最终报告', risk_level: 'high', recommendations: [],
  issues: [{ clause: '第12条：责任限制', risk: '合成风险说明，用于展示验证。', risk_category: 'LIABILITY', severity: 'high', suggestion: '请核对合同约定。', evidence: [], requires_legal_evidence: true, legal_citation_ids: ['LC' + '1'.repeat(200)] }],
  sources: [{ type: 'legal', citation_id: 'LC' + '1'.repeat(200), law_name: '合成法律名称', article_number: '第1条', status: 'unknown', source: '合成来源', source_url: 'https://law.example.org/path?token=URL_SECRET' }],
}
const options = { skills: [{ id: 'saas_contract_review', label: 'SaaS 合同审查', professional: true, review_dimensions: [] }], review_modes: [{ id: 'party_a', label: '甲方立场审查', description: '合成模式' }] }
async function run(browser, viewport) {
  const context = await browser.newContext({ viewport })
  await context.addInitScript(() => {
    if (!sessionStorage.getItem('seeded')) { localStorage.setItem('legal_ai_token', 'synthetic-session'); sessionStorage.setItem('seeded', '1') }
  })
  const page = await context.newPage(), calls = [], errors = []
  page.on('pageerror', error => errors.push(error.message))
  let exists = false, status = 'ACTIVE', stored = [], sendError = 0, readError = 0, offline = false, release
  let gate = null
  const info = id => ({ conversationId: id, taskId: id === 'c1' ? 7 : null, documentId: 3, status, skillId: 'saas_contract_review', skillVersion: 'v1.0', reviewMode: 'party_a' })
  await page.route(url => url.pathname.startsWith('/api/'), async route => {
    const request = route.request(), path = new URL(request.url()).pathname, method = request.method()
    calls.push({ path, method, body: request.postData() })
    const reply = (data, code = 200) => route.fulfill({ status: code, contentType: 'application/json', body: JSON.stringify({ code, message: code === 200 ? 'success' : 'RAW_TRACE_SENTINEL', data }) })
    if (path === '/api/review-options') return reply(options)
    if (path === '/api/documents') return reply([{ id: 3, taskId: 7, filename: 'Synthetic.txt', documentId: 'synthetic-document', status: 'SUCCESS' }])
    if (path === '/api/tasks/7') return reply({ id: 7, status: 'SUCCESS', result: JSON.stringify({ analysis: report, review_configuration: { skill_id: 'saas_contract_review', review_mode: 'party_a', focus_dimensions: [], custom_topic_count: 0 } }) })
    if (path === '/api/tasks/7/conversations') {
      if (method === 'POST') { exists = true; assert.equal(request.postData(), null); return reply({ conversationId: 'c1' }) }
      return reply(exists ? [{ conversationId: 'c1', status, updatedAt: '2026-01-01' }] : [])
    }
    if (/^\/api\/conversations\/c[12]$/.test(path)) {
      if (offline) return route.abort('failed')
      if (readError) return reply(null, readError)
      return reply(info(path.endsWith('c1') ? 'c1' : 'c2'))
    }
    if (/^\/api\/conversations\/c[12]\/messages$/.test(path)) {
      const id = path.includes('/c1/') ? 'c1' : 'c2'
      if (method === 'GET') return reply(id === 'c1' ? stored : [])
      const body = request.postDataJSON()
      assert.deepEqual(Object.keys(body), ['message'])
      assert.equal(body.message, body.message.trim())
      assert.ok(body.message.length > 0)
      if (sendError) return reply(null, sendError)
      const sequence = stored.length + 1
      const userTurn = { turnId: 'u' + sequence, conversationId: id, sequenceNumber: sequence, role: 'USER', message: body.message, status: 'COMPLETED' }
      const event = { turnId: 'e' + sequence, conversationId: id, sequenceNumber: sequence + 1, role: 'SYSTEM_EVENT', message: 'APPROVAL_APPROVED', status: 'COMPLETED' }
      const assistantTurn = { turnId: 'a' + sequence, conversationId: id, sequenceNumber: sequence + 2, role: 'ASSISTANT', status: 'COMPLETED', message: JSON.stringify({ analysis: { ...report, summary: `合成最终回复 ${sequence}` }, hidden_reasoning: 'HIDDEN_SENTINEL', provider_response: 'RAW_PROVIDER_SENTINEL' }) }
      if (gate) await gate
      stored.push(userTurn, event, assistantTurn)
      return reply({ userTurn, assistantTurn, response: { hidden_reasoning: 'RAW_ENVELOPE_SENTINEL' } })
    }
    throw new Error(`Unexpected API blocked: ${method} ${path}`)
  })
  const posts = () => calls.filter(call => call.method === 'POST' && call.path.endsWith('/messages'))
  const input = () => page.getByRole('textbox', { name: '输入法律问题' })
  const send = () => page.getByRole('button', { name: '发送', exact: true })
  async function frame(name) {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'horizontal overflow')
    const bounds = await input().boundingBox()
    assert.ok(bounds && bounds.y >= 0 && bounds.y + bounds.height <= viewport.height, 'composer must stay visible')
    if (output) { fs.mkdirSync(output, { recursive: true }); await page.screenshot({ path: `${output}/${viewport.width}-${name}.png` }) }
  }
  await page.goto(`${base}/tasks/7`)
  await page.getByText('风险总览', { exact: true }).waitFor()
  await page.locator('[data-finding-index="0"]').getByRole('button', { name: '继续询问', exact: true }).click()
  await page.getByRole('button', { name: '创建会话并进入' }).click()
  await page.waitForURL(/conversations\/c1/)
  await page.getByTestId('finding-context').getByText('当前讨论：第12条：责任限制').waitFor()
  await page.getByText(/Synthetic.txt · SaaS 合同审查 · 甲方立场审查/).waitFor()
  assert.equal(posts().length, 0)
  await page.getByText('你可以围绕当前合同继续提问。', { exact: false }).waitFor()
  assert.equal(await send().isDisabled(), true)
  await input().fill('   ')
  assert.equal(await send().isDisabled(), true)
  for (const question of ['为什么这是风险？', '合同原文在哪里？', '中国法律依据是什么？', '帮我修改这个条款']) {
    await page.getByRole('button', { name: question, exact: true }).click()
    assert.equal(await input().inputValue(), question)
    assert.equal(posts().length, 0)
  }
  await frame('empty-and-context')
  gate = new Promise(resolve => { release = resolve })
  await send().click()
  await page.getByText('法律助手正在分析…', { exact: true }).waitFor()
  assert.equal(await page.locator('.pending-turn').count(), 1)
  assert.equal(await send().isDisabled(), true)
  await frame('sending')
  release(); gate = null
  await page.getByText('合成最终回复 1', { exact: true }).waitFor()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  assert.equal(await input().inputValue(), '')
  await page.locator('[data-turn-role="SYSTEM_EVENT"]').getByText('审批已通过', { exact: true }).waitFor()
  assert.equal(await page.locator('[data-turn-role="SYSTEM_EVENT"].system-turn').count(), 1)
  assert.equal(await page.locator('[data-turn-role="SYSTEM_EVENT"].assistant-turn').count(), 0)
  await input().fill('请继续解释第12条的合同依据。')
  await send().click()
  await page.getByText('合成最终回复 4', { exact: true }).waitFor()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  assert.equal(posts().length, 2)
  assert.equal(await page.locator('[data-turn-role="USER"]').count(), 2)
  assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 2)
  assert.equal(await page.getByText(/HIDDEN_SENTINEL|RAW_PROVIDER_SENTINEL|RAW_ENVELOPE_SENTINEL|URL_SECRET/).count(), 0)
  assert.ok(await page.locator('.history-scroll').evaluate(el => el.scrollHeight > el.clientHeight))
  await frame('two-rounds')
  sendError = 502
  await input().fill('保留这条失败草稿')
  await send().click()
  await page.getByRole('alert').filter({ hasText: '当前 法律助手服务暂不可用' }).waitFor()
  assert.equal(await input().inputValue(), '保留这条失败草稿')
  assert.equal(await send().isDisabled(), true)
  assert.equal(posts().length, 3)
  assert.equal(await page.getByText('RAW_TRACE_SENTINEL').count(), 0)
  await frame('sanitized-error')
  sendError = 0
  await page.getByRole('button', { name: '刷新记录' }).click()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  assert.equal(posts().length, 3)
  assert.equal(await input().inputValue(), '保留这条失败草稿')
  status = 'WAITING_APPROVAL'
  await page.getByRole('button', { name: '刷新记录' }).click()
  await page.getByText('需要人工确认', { exact: false }).first().waitFor()
  assert.equal(await send().isDisabled(), true)
  await page.getByRole('button', { name: '查看人工审核', exact: true }).click()
  await page.getByRole('dialog').getByText('当前记录未提供可读取的审批引用。', { exact: false }).waitFor()
  assert.equal(calls.some(call => call.path.includes('/approvals')), false)
  await page.getByRole('button', { name: '关闭此对话框' }).click()
  status = 'ACTIVE'
  // Slow response cannot populate a different conversation after navigation.
  await page.getByRole('button', { name: '刷新记录' }).click()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  gate = new Promise(resolve => { release = resolve })
  await input().fill('迟到的旧会话问题')
  await send().click()
  await page.getByText('法律助手正在分析…', { exact: true }).waitFor()
  await page.evaluate(() => { history.pushState({}, '', '/conversations/c2'); window.dispatchEvent(new PopStateEvent('popstate')) })
  await page.getByText('你可以围绕当前合同继续提问。', { exact: false }).waitFor()
  release(); gate = null
  await page.getByRole('button', { name: '刷新记录' }).click()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  assert.equal(await page.getByText('迟到的旧会话问题', { exact: true }).count(), 0)
  assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 0)
  for (const code of [403, 404]) {
    readError = code
    await page.goto(`${base}/conversations/c1`)
    await page.getByRole('alert').waitFor()
    assert.equal(await input().isDisabled(), true)
    assert.equal(await page.getByText('RAW_TRACE_SENTINEL').count(), 0)
  }
  readError = 0; offline = true
  await page.goto(`${base}/conversations/c1`)
  await page.getByRole('alert').filter({ hasText: '当前 法律助手服务暂不可用' }).waitFor()
  offline = false; readError = 401
  await page.goto(`${base}/conversations/c1`)
  await page.waitForURL(/\/login/)
  assert.equal(await page.getByText('RAW_TRACE_SENTINEL').count(), 0)
  assert.deepEqual(errors, [])
  assert.equal(calls.some(call => call.path.startsWith('/api/agent')), false)
  console.log(`${viewport.width}x${viewport.height}: create/finding-context/two-turn-send/fill-only/system-events/trust/error-reconcile/approval-gate/route-isolation PASS; real model calls 0`)
  await context.close()
}
;(async () => { const browser = await chromium.launch({ headless: true }); try { for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) await run(browser, viewport) } finally { await browser.close() } })().catch(error => { console.error(error); process.exitCode = 1 })
