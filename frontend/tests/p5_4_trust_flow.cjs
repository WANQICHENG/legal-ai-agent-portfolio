// P5.4 trust display browser audit; builds on the existing synthetic flow. Requires Playwright externally; intercepts every API.
// No real login, upload, database, retrieval, or model request is permitted.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { chromium } = require('playwright')

function syntheticPdf() {
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] /Resources << >> /Contents 5 0 R >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] /Resources << >> /Contents 5 0 R >>',
    '<< /Length 0 >>\nstream\n\nendstream',
  ]
  let pdf = '%PDF-1.4\n'
  const offsets = [0]
  objects.forEach((object, i) => {
    offsets.push(Buffer.byteLength(pdf))
    pdf += `${i + 1} 0 obj\n${object}\nendobj\n`
  })
  const xref = Buffer.byteLength(pdf)
  pdf += 'xref\n0 6\n0000000000 65535 f \n'
  pdf += offsets.slice(1).map(offset => String(offset).padStart(10, '0') + ' 00000 n \n').join('')
  pdf += `trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`
  return Buffer.from(pdf)
}
const base = process.env.P54_BASE_URL || 'http://127.0.0.1:5173'
const output = process.env.P54_SCREENSHOTS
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
  summary: '合成合同审查报告，仅用于界面验证。', risk_level: 'low', recommendations: [],
  issues: ['critical', 'high', 'medium', 'low', 'unknown'].map((severity, i) => ({
    clause: `第 ${i + 1} 条：合成风险事项`,
    risk_category: ['PAYMENT', 'TERMINATION', 'PAYMENT', 'DATA_PROTECTION', null][i], risk: '用于验证风险详情呈现的合成文字。', severity,
    evidence: i === 2 ? [] : [{ document_id: 'synthetic-document', filename: 'Synthetic.txt', page: null,
      chunk_index: i, quote: 'UNVERIFIED_QUOTE_MUST_NOT_RENDER' }],
    suggestion: '请核对合同原文。', requires_legal_evidence: true, legal_citation_ids: i === 2 ? [] : i === 1 ? ['C1', 'MISSING_CITATION'] : ['C1'],
  })),
  sources: [
    { type: 'legal', citation_id: 'C1', law_name: '合成法律来源', article_number: '第1条', status: 'unknown', source: 'Synthetic source', version: 'fixture-version-1', evidence_id: 'L1', article_id: 'fixture-article', content_hash: 'a'.repeat(64), source_url: 'https://laws.example.org/private-path?token=QUERY_SECRET#FRAGMENT_SECRET', provider_response: 'PROVIDER_SENTINEL' },
    { type: 'legal', citation_id: 'C2', law_name: '未绑定的来源', article_number: '第2条', status: 'unknown', source: 'Unlinked source' },
  ],
  hidden_reasoning: 'INTERNAL_SENTINEL_MUST_NOT_RENDER',
}
const modes = ['comprehensive', 'party_a', 'party_b', 'clause_focused', 'custom'].map(id => ({
  id, label: id === 'party_a' ? '甲方立场审查' : id === 'party_b' ? '乙方立场审查' : '综合审查', description: '合成模式',
}))

async function run(browser, viewport, audit = {}) {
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
  let pdfMode = false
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
    if (path === '/api/documents/3/content' && pdfMode) return route.fulfill({ status: 200, contentType: 'application/pdf', body: syntheticPdf() })
    if (path === '/api/documents') return reply([{ id: 3, userId: 1, filename: pdfMode ? 'Synthetic.pdf' : 'Synthetic.txt', documentId: 'synthetic-document', taskId: 7, status: 'SUCCESS' }])
    if (path === '/api/tasks/7' && networkFails) return route.abort('failed')
    if (path === '/api/tasks/7') return reply({ id: 7, status, progress: '50%', result: malformed ? '{invalid-json' : status === 'FAILED' ? 'INTERNAL_SENTINEL_MUST_NOT_RENDER' : JSON.stringify({ analysis: emptyReport ? { ...report, issues: [] } : pdfMode ? { ...report, issues: report.issues.map(issue => ({ ...issue, evidence: issue.evidence.map(e => ({ ...e, filename: 'Synthetic.pdf', page: 2 })) })) } : report, review_configuration: { skill_id: 'saas_contract_review', review_mode: 'party_a', focus_dimensions: [], custom_topic_count: 0 } }) }, taskHttpStatus)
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
  await audit.beforeUpload?.(page, base)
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
  await audit.report?.(page)
  assert.equal(await page.getByTestId('overall-risk').textContent(), '低风险')
  assert.equal(await page.locator('.category-row').count(), 4)
  assert.equal(await page.getByText('UNVERIFIED_QUOTE_MUST_NOT_RENDER').count(), 0)
  await page.locator('.category-row').filter({ hasText: '付款风险' }).click()
  assert.equal(await page.locator('.risk-item').count(), 2)
  await page.getByRole('button', { name: /^高风险/ }).click()
  await waitText('当前筛选没有风险事项')
  await page.getByRole('button', { name: '查看全部风险', exact: true }).click()
  await screenshot('report')
  assert.equal(await page.locator('.risk-item').count(), 5)
  await page.getByRole('button', { name: /^高风险/ }).click()
  assert.equal(await page.locator('.risk-item').count(), 1)
  await page.locator('.risk-item > summary').click()
  await waitText('合成法律来源')
  const detail = page.locator('.risk-item')
  await detail.getByText('查看来源指纹元数据', { exact: true }).click()
  await detail.getByText('laws.example.org', { exact: true }).waitFor()
  await detail.getByText('fixture-version-1', { exact: true }).waitFor()
  assert.equal(await detail.locator('blockquote').count(), 0)
  assert.equal(await detail.getByRole('button', { name: '查看合同原文', exact: true }).isDisabled(), true)
  assert.equal(await page.getByText(/UNVERIFIED_QUOTE_MUST_NOT_RENDER|QUERY_SECRET|FRAGMENT_SECRET|PROVIDER_SENTINEL/).count(), 0)
  await detail.getByRole('link', { name: /验证记录/ }).click()
  await screenshot('trust-detail')
  await page.evaluate(() => { document.documentElement.style.zoom = '1.25' })
  await screenshot('trust-zoom125')
  await page.evaluate(() => { document.documentElement.style.zoom = '1' })
  await page.locator('.risk-item').getByText('引用来源缺失', { exact: true }).waitFor()
  await page.locator('.risk-item').getByText('完整性验证：未提供', { exact: true }).first().waitFor()
  assert.equal(await page.locator('.risk-item').getByText('PASS', { exact: true }).count(), 0)
  assert.equal(await page.locator('.risk-item').getByText('未绑定的来源').count(), 0)
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  await page.locator('.risk-item').getByRole('button', { name: '继续询问', exact: true }).click()
  await page.waitForURL(/finding=2/)
  await waitText('来自审查报告第 2 项风险')
  await waitText('关联会话记录')
  await waitText('合成历史问题')
  await screenshot('conversation')
  assert.equal(calls.some(call => /\/conversations/.test(call.path) && call.method !== 'GET'), false)
  assert.equal(calls.some(call => /\/agent/.test(call.path)), false)
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  pdfMode = true
  await page.goto(`${base}/tasks/7`)
  await waitText('第 1 / 2 页')
  // P5.4 hides unverified evidence quotes; original-file paging remains independent.
  assert.equal(await page.locator('.risk-item').first().getByRole('button', { name: '查看合同原文', exact: true }).isDisabled(), true)
  await page.getByRole('button', { name: '下一页', exact: true }).click()
  await waitText('第 2 / 2 页')
  await screenshot('evidence-locator')
  pdfMode = false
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
  // A finding without contract evidence/citations must not acquire fabricated trust.
  await page.reload()
  await waitText('风险总览')
  await page.getByRole('button', { name: /^中风险/ }).click()
  await page.locator('.risk-item > summary').click()
  await waitText('暂无可展示的已验证合同依据')
  await waitText('该事项需要法律依据，但报告未返回引用')
  await page.locator('.risk-item').getByRole('button', { name: '继续询问', exact: true }).click()
  assert.match(page.url(), /tasks\/7/)
  await waitText('当前审查暂无关联会话')
  uploadFails = true
  await page.goto(`${base}/documents/upload`)
  await waitText('SaaS 服务合同审查')
  await page.locator('input[type=file]').setInputFiles({ name: 'Synthetic.txt', mimeType: 'text/plain', buffer: Buffer.from('Synthetic') })
  await page.getByRole('button', { name: '开始合同审查' }).click()
  await waitText('无法创建审查任务，请稍后重试。')
  assert.equal(await page.getByText('INTERNAL_SENTINEL_MUST_NOT_RENDER').count(), 0)
  assert.deepEqual(consoleErrors, [])
  console.log(`${viewport.width}x${viewport.height}: trust-timeline/withheld-quotes/provenance/redaction/zoom/read-only-conversation PASS; model calls 0`)
  await context.close()
}

async function main() {
  const browser = await chromium.launch({ headless: true })
  try { for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }, { width: 390, height: 844 }]) await run(browser, viewport) }
  finally { await browser.close() }
}
module.exports = { run }
if (require.main === module) main().catch(error => { console.error(error); process.exitCode = 1 })
