// Optional browser audit. Requires Playwright externally; intercepts every API.
// No real login, upload, database, retrieval, or model request is permitted.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { chromium } = require('playwright')

const base = process.env.P52_BASE_URL || 'http://127.0.0.1:5173'
const output = process.env.P52_SCREENSHOTS
const types = ['saas_contract_review', 'nda_review', 'service_agreement_review'].map((id, i) => ({
  review_type_id: id, default_skill_id: id,
  display_name: ['SaaS 服务合同审查', 'NDA 保密协议审查', '服务协议审查'][i],
  description: '合成界面测试配置，不是法律结论。', supported_contract_types: ['Synthetic'],
  available_review_modes: ['comprehensive', 'risk_scan', 'clause_focused'],
  review_dimensions: [{ id: 'payment', label: '付款' }, { id: 'termination', label: '终止' }],
  review_modes: [
    { id: 'comprehensive', display_name: '综合审查', enabled: true, description: '综合范围' },
    { id: 'risk_scan', display_name: '风险扫描', enabled: true, description: '复用综合审查' },
    { id: 'clause_focused', display_name: '条款专项', enabled: true, description: '至少选择一项' },
    { id: 'revision_advice', display_name: '修改建议', enabled: false, description: '仅 metadata' },
  ],
}))
const report = {
  summary: '合成合同审查报告，仅用于界面验证。', risk_level: 'high', recommendations: [],
  issues: ['critical', 'high', 'medium', 'low', 'unknown'].map((severity, i) => ({
    clause: `第 ${i + 1} 条：合成风险事项`, risk: '用于验证风险详情呈现的合成文字。', severity,
    evidence: [{ document_id: 'synthetic-document', filename: 'Synthetic.txt', page: null,
      chunk_index: i, quote: '这是一段合成合同依据。' }],
    suggestion: '请核对合同原文。', requires_legal_evidence: true, legal_citation_ids: ['C1'],
  })),
  sources: [
    { type: 'legal', citation_id: 'C1', law_name: '合成法律来源', article_number: '第1条', status: 'unknown', source: 'Synthetic source' },
    { type: 'legal', citation_id: 'C2', law_name: '未绑定的来源', article_number: '第2条', status: 'unknown', source: 'Unlinked source' },
  ],
  hidden_reasoning: 'INTERNAL_SENTINEL_MUST_NOT_RENDER',
}
const modes = ['comprehensive', 'party_a', 'party_b', 'clause_focused', 'custom'].map(id => ({
  id, label: id === 'party_a' ? '甲方立场审查' : id === 'party_b' ? '乙方立场审查' : '综合审查', description: '合成模式',
}))

async function run(browser, viewport) {
  const context = await browser.newContext({ viewport })
  await context.addInitScript(() => localStorage.setItem('legal_ai_token', 'synthetic-ui-session'))
  const page = await context.newPage()
  const consoleErrors = []
  page.on('pageerror', error => consoleErrors.push(error.message))
  let status = 'PROCESSING'
  let taskHttpStatus = 200
  let uploadFails = false
  let conversations = true
  let malformed = false
  let emptyReport = false
  let networkFails = false
  const calls = []
  await page.route(url => url.pathname.startsWith('/api/'), async route => {
    const req = route.request(), path = new URL(req.url()).pathname
    calls.push({ path, method: req.method() })
    const reply = (data, httpStatus = 200) => route.fulfill({ status: httpStatus, contentType: 'application/json', body: JSON.stringify({ code: httpStatus, message: httpStatus === 200 ? 'success' : 'INTERNAL_SENTINEL_MUST_NOT_RENDER', data }) })
    if (path === '/api/review-types') return reply(types)
    if (path === '/api/review-options') return reply({ skills: [{ id: 'generic', label: '通用合同审查', review_dimensions: [] }, ...types.map(item => ({ id: item.default_skill_id, label: item.display_name, review_dimensions: item.review_dimensions }))], review_modes: modes })
    if (path.endsWith('/selection')) {
      const body = req.postDataJSON()
      return reply({ skillId: path.split('/')[3], reviewMode: body.reviewMode === 'risk_scan' ? 'comprehensive' : body.reviewMode, focusDimensions: body.focusDimensions, customTopics: [] })
    }
    if (path === '/api/documents/upload') {
      if (uploadFails) return reply(null, 500)
      assert.match(req.postDataBuffer().toString(), /party_a/)
      return reply({ documentId: 3, documentIdString: 'synthetic-document', taskId: 7, status: 'PENDING' })
    }
    if (path === '/api/documents') return reply([{ id: 3, userId: 1, filename: 'Synthetic.txt', documentId: 'synthetic-document', taskId: 7, status: 'SUCCESS' }])
    if (path === '/api/tasks/7' && networkFails) return route.abort('failed')
    if (path === '/api/tasks/7') return reply({ id: 7, status, progress: '50%', result: malformed ? '{invalid-json' : status === 'FAILED' ? 'INTERNAL_SENTINEL_MUST_NOT_RENDER' : JSON.stringify({ analysis: emptyReport ? { ...report, issues: [] } : report, review_configuration: { skill_id: 'saas_contract_review', review_mode: 'party_a', focus_dimensions: [], custom_topic_count: 0 } }) }, taskHttpStatus)
    if (path === '/api/tasks/7/conversations') return reply(conversations ? [{ conversationId: 'synthetic-conversation', status: 'ACTIVE', updatedAt: '2026-01-01' }] : [])
    if (path === '/api/conversations/synthetic-conversation') return reply({ conversationId: 'synthetic-conversation', status: 'ACTIVE', taskId: 7, documentId: 3 })
    if (path === '/api/conversations/synthetic-conversation/messages' && req.method() === 'GET') return reply([
      { turnId: 't1', sequenceNumber: 1, role: 'USER', message: '合成历史问题', status: 'COMPLETED' },
      { turnId: 't2', sequenceNumber: 2, role: 'ASSISTANT', message: JSON.stringify({ analysis: report }), status: 'COMPLETED' },
    ])
    throw new Error(`Unexpected API request blocked: ${req.method()} ${path}`)
  })
  const waitText = text => page.getByText(text, { exact: false }).first().waitFor()
  const screenshot = async name => {
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'Horizontal overflow')
    if (output) { fs.mkdirSync(output, { recursive: true }); await page.screenshot({ path: `${output}/${viewport.width}-${name}.png`, fullPage: true }) }
  }
  await page.goto(`${base}/documents/upload`)
  await waitText('SaaS 服务合同审查')
  await page.locator('input[type=file]').setInputFiles({ name: 'Synthetic.txt', mimeType: 'text/plain', buffer: Buffer.from('Synthetic UI fixture') })
  await page.getByText('甲方', { exact: true }).click()
  await screenshot('setup')
  await page.getByRole('button', { name: '开始合同审查' }).click()
  await waitText('正在分析合同…')
  assert.equal(await page.getByText('50%', { exact: true }).count(), 0)
  await screenshot('progress')
  status = 'SUCCESS'
  await waitText('风险总览')
  await screenshot('report')
  assert.equal(await page.locator('.risk-item').count(), 5)
  await page.getByRole('button', { name: /^高风险/ }).click()
  assert.equal(await page.locator('.risk-item').count(), 1)
  await page.locator('.risk-item > summary').click()
  await waitText('合成法律来源')
  assert.equal(await page.locator('.risk-item').getByText('未绑定的来源').count(), 0)
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  await page.getByRole('button', { name: '查看相关法律依据', exact: true }).click()
  await waitText('关联会话记录')
  await waitText('合成历史问题')
  await screenshot('conversation')
  assert.equal(calls.some(call => /\/conversations/.test(call.path) && call.method !== 'GET'), false)
  assert.equal(calls.some(call => /\/agent/.test(call.path)), false)
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  status = 'FAILED'
  await page.goto(`${base}/tasks/7`)
  await waitText('本次分析未完成')
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  status = 'SUCCESS'; malformed = true
  await page.reload(); await waitText('报告格式无法识别')
  malformed = false; taskHttpStatus = 403
  await page.reload(); await waitText('内容不存在或您没有访问权限')
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  taskHttpStatus = 200; conversations = false
  await page.reload(); await waitText('当前审查暂无关联会话')
  emptyReport = true
  await page.reload(); await waitText('报告暂未列出风险事项')
  assert.equal(await page.locator('.risk-item').count(), 0)
  emptyReport = false; networkFails = true
  await page.reload(); await waitText('网络连接中断')
  networkFails = false
  uploadFails = true
  await page.goto(`${base}/documents/upload`)
  await waitText('SaaS 服务合同审查')
  await page.locator('input[type=file]').setInputFiles({ name: 'Synthetic.txt', mimeType: 'text/plain', buffer: Buffer.from('Synthetic') })
  await page.getByRole('button', { name: '开始合同审查' }).click()
  await waitText('无法创建审查任务，请稍后重试。')
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  assert.deepEqual(consoleErrors, [])
  console.log(`${viewport.width}x${viewport.height}: setup/progress/report/filter/citation/conversation/error states PASS; model calls 0`)
  await context.close()
}

;(async () => {
  const browser = await chromium.launch({ headless: true })
  try { for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) await run(browser, viewport) }
  finally { await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
