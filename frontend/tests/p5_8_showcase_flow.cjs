// One continuous desktop showcase using existing P5.4 fixtures plus external
// conversation/approval fixtures. Never substitutes a production runtime.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const { chromium } = require('playwright')
const { run } = require('./p5_4_trust_flow.cjs')
const output = process.env.P58_SCREENSHOTS
async function capture(page, name) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, `${name}: horizontal overflow`)
  assert.ok((await page.locator('body').innerText()).length > 100, `${name}: blank page`)
  assert.equal(await page.getByText(/INTERNAL_SENTINEL_MUST_NOT_RENDER|RAW_STACK_SENTINEL|PROVIDER_SENTINEL|QUERY_SECRET/).count(), 0)
  if (output) {
    fs.mkdirSync(output, { recursive: true })
    await page.screenshot({ path: `${output}/${page.viewportSize().width}-${name}.png`, animations: 'disabled' })
  }
}
async function beforeUpload(page, base) {
  await page.goto(base)
  await page.evaluate(() => localStorage.removeItem('legal_ai_token'))
  await page.getByRole('heading', { name: /读懂合同风险/ }).waitFor()
  await page.getByText('从合同原文出发，清晰呈现风险与依据', { exact: true }).waitFor()
  await page.getByText('人工审核', { exact: true }).waitFor()
  await capture(page, 'landing')
  await page.getByTestId('start-review').click()
  await page.waitForURL(/\/login\?redirect=/)
  assert.equal(new URL(page.url()).searchParams.get('redirect'), '/documents/upload')
  await page.route('**/api/auth/login', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ code: 200, data: { token: 'synthetic-showcase-session' } }) }))
  await page.getByPlaceholder('请输入用户名').fill('synthetic-demo-user')
  await page.locator('input[autocomplete="current-password"]').fill('synthetic-test-only')
  await page.getByRole('button', { name: '登录', exact: true }).click()
  await page.waitForURL(/\/documents\/upload$/)
  await page.getByText('SaaS 服务合同审查', { exact: false }).first().waitFor()
  assert.equal(await page.locator('input[value="revision_advice"]').isDisabled(), true)
  assert.equal(await page.getByRole('button', { name: '开始合同审查' }).isDisabled(), true)
  await capture(page, 'upload-empty')
  // Existing harness continues: select file, SaaS + comprehensive + Party A,
  // submit upload, confirm progress (not 50%), then receive the report.
}
async function report(page) {
  await capture(page, 'risk-dashboard')
  assert.equal(await page.getByTestId('overall-risk').textContent(), '低风险') // Existing report value; never recompute.
  await page.getByRole('button', { name: /^高风险/ }).click()
  const finding = page.locator('.risk-item')
  await finding.locator(':scope > summary').click()
  await finding.getByText('合成法律来源', { exact: false }).waitFor()
  await finding.getByText('laws.example.org', { exact: true }).waitFor()
  await finding.getByText('完整性验证：未提供', { exact: true }).first().waitFor()
  assert.equal(await finding.locator('blockquote').count(), 0)
  assert.equal(await finding.getByRole('button', { name: '查看合同原文', exact: true }).isDisabled(), true)
  await capture(page, 'finding-trust')
  const id = 'synthetic-conversation'
  let status = 'ACTIVE', approvalStatus = 'PENDING', sends = 0, decisions = 0
  const turns = [{ turnId: 't1', conversationId: id, sequenceNumber: 1, role: 'USER', message: '合成历史问题', status: 'COMPLETED' }]
  const approval = () => ({ approvalId: 'showcase-approval', conversationId: id, status: approvalStatus, requestedAction: 'FURTHER_ANALYSIS', findingId: null, createdAt: '2026-09-03T12:00:00', expiresAt: '2026-09-03T12:30:00', decidedAt: approvalStatus === 'APPROVED' ? '2026-09-03T12:10:00' : null })
  await page.route(`**/api/conversations/${id}`, route => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ data: { conversationId: id, status, taskId: 7, documentId: 3, skillId: 'saas_contract_review', reviewMode: 'party_a' } }) }))
  await page.route(`**/api/conversations/${id}/messages`, async route => {
    const reply = data => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ data }) })
    if (route.request().method() === 'GET') return reply(turns)
    const body = route.request().postDataJSON()
    assert.deepEqual(Object.keys(body), ['message'])
    assert.equal(status, 'ACTIVE')
    sends++
    const userTurn = { turnId: `u-${sends}`, conversationId: id, sequenceNumber: turns.length + 1, role: 'USER', message: body.message, status: 'COMPLETED' }
    const assistantTurn = { turnId: `a-${sends}`, conversationId: id, sequenceNumber: turns.length + 2, role: 'ASSISTANT', status: 'COMPLETED', message: JSON.stringify({ analysis: { summary: `第 ${sends} 轮合成后续回复`, risk_level: 'unknown', issues: [], sources: [], recommendations: [] } }) }
    turns.push(userTurn, assistantTurn)
    if (sends === 2) {
      status = 'WAITING_APPROVAL'
      turns.push({ turnId: 'requested', conversationId: id, sequenceNumber: turns.length + 1, role: 'SYSTEM_EVENT', message: 'APPROVAL_REQUESTED', responseReference: 'approval:showcase-approval', status: 'COMPLETED' })
    }
    return reply({ userTurn, assistantTurn })
  })
  await page.route('**/api/approvals/showcase-approval', route => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ data: approval() }) }))
  await page.route('**/api/approvals/showcase-approval/decision', async route => {
    assert.deepEqual(route.request().postDataJSON(), { decision: 'APPROVE', comment: '仅供人工审计' })
    decisions++; approvalStatus = 'APPROVED'; status = 'ACTIVE'
    turns.push({ turnId: 'approved', conversationId: id, sequenceNumber: turns.length + 1, role: 'SYSTEM_EVENT', message: 'APPROVAL_APPROVED', responseReference: 'approval:showcase-approval', status: 'COMPLETED' })
    return route.fulfill({ contentType: 'application/json', body: JSON.stringify({ data: approval() }) })
  })
  await finding.getByRole('button', { name: '继续询问', exact: true }).click()
  await page.waitForURL(/finding=2/)
  await page.getByTestId('finding-context').waitFor()
  await page.getByText('当前会话未返回人工审核请求。', { exact: false }).waitFor()
  const input = page.locator('#follow-up-message')
  await page.getByRole('button', { name: '为什么这是风险？', exact: true }).click()
  assert.equal(await input.inputValue(), '为什么这是风险？'); assert.equal(sends, 0)
  for (let round = 1; round <= 2; round++) {
    await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
    if (round === 2) await input.fill('请说明合同原文如何定位。')
    await page.getByRole('button', { name: '发送', exact: true }).click()
    await page.getByText(`第 ${round} 轮合成后续回复`, { exact: true }).waitFor()
  }
  assert.equal(sends, 2)
  await page.getByRole('button', { name: '查看人工审核', exact: true }).click()
  await page.locator('[data-approval-status="PENDING"]').waitFor()
  await page.waitForFunction(() => document.getAnimations().every(a => a.playState !== 'running'))
  await capture(page, 'human-review')
  const box = await page.locator('.el-dialog').boundingBox()
  assert.ok(box.y >= 0 && box.y + box.height <= page.viewportSize().height)
  await page.locator('#approval-comment').fill('仅供人工审计')
  await page.getByRole('dialog').getByRole('button', { name: '批准', exact: true }).click()
  await page.locator('[data-approval-status="APPROVED"]').waitFor()
  assert.equal(sends, 2); assert.equal(decisions, 1)
  await capture(page, 'approved')
  await page.getByRole('button', { name: '返回会话继续提问', exact: true }).click()
  await page.locator('[data-turn-role="SYSTEM_EVENT"]').filter({ hasText: '审批已通过' }).waitFor()
  assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 2)
  assert.equal(await page.getByText('仅供人工审计', { exact: true }).count(), 0)
  await capture(page, 'conversation-final')
  await page.getByRole('button', { name: '← 返回审查', exact: true }).click()
  await page.getByText('风险总览', { exact: true }).waitFor()
  await capture(page, 'back-to-report')
  // Reused harness continues with filters, evidence metadata, safe error/empty
  // states and upload failure. This does not exercise any live service.
}
;(async () => {
  const browser = await chromium.launch({ headless: true })
  try {
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
      await run(browser, viewport, { beforeUpload, report })
      console.log(`${viewport.width}x${viewport.height}: continuous landing/login/upload/SaaS/comprehensive/Party-A/progress/dashboard/evidence/two-turns/HITL/return PASS; model calls 0`)
    }
  } finally { await browser.close() }
})().catch(error => { console.error(error); process.exitCode = 1 })
