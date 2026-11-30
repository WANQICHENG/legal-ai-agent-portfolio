// Deterministic external API fixtures only; production UI never fabricates approvals.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const base = process.env.P57_BASE_URL || 'http://127.0.0.1:5173'
const output = process.env.P57_SCREENSHOTS
async function run(browser, viewport) {
  const context = await browser.newContext({ viewport })
  await context.addInitScript(() => { if (!sessionStorage.getItem('seeded')) { localStorage.setItem('legal_ai_token', 'synthetic-session'); sessionStorage.setItem('seeded', '1') } })
  const page = await context.newPage(), calls = [], errors = []
  page.on('pageerror', e => errors.push(e.message))
  let state, history, decisionError, readError, responseOverride, sendError, gate, release, noReference, offline
  function reset(status = 'PENDING') {
    state = status; decisionError = 0; readError = 0; responseOverride = null; sendError = 0; gate = null; noReference = false; offline = false
    history = [{ turnId: 'event1', conversationId: 'c1', sequenceNumber: 1, role: 'SYSTEM_EVENT', message: ['PENDING', 'CREATED'].includes(status) ? 'APPROVAL_REQUESTED' : `APPROVAL_${status}`, responseReference: 'approval:a1', status: 'COMPLETED' }]
  }
  reset()
  const approval = () => ({ approvalId: 'a1', conversationId: 'c1', status: state, requestedAction: 'FURTHER_ANALYSIS', findingId: null, createdAt: '2026-09-03T12:00:00', expiresAt: '2026-09-03T12:30:00', decidedAt: state === 'PENDING' ? null : '2026-09-03T12:10:00', agentRunId: 'INTERNAL_RUN_SENTINEL', prompt: 'RAW_PROMPT_SENTINEL' })
  await page.route(url => url.pathname.startsWith('/api/'), async route => {
    const request = route.request(), path = new URL(request.url()).pathname, method = request.method()
    calls.push({ path, method, body: request.postData() })
    const reply = (data, code = 200) => route.fulfill({ status: code, contentType: 'application/json', body: JSON.stringify({ code, message: code === 200 ? 'success' : 'RAW_STACK_SENTINEL', data }) })
    if (path === '/api/documents') return reply([{ id: 3, filename: '合成人工审核示例.txt' }])
    if (path === '/api/review-options') return reply({ skills: [], review_modes: [] })
    if (path === '/api/conversations/c1') return reply({ conversationId: 'c1', taskId: null, documentId: 3, status: state === 'PENDING' ? 'WAITING_APPROVAL' : 'ACTIVE' })
    if (path === '/api/conversations/c1/messages') {
      if (method === 'GET') return reply(noReference ? [] : history)
      assert.deepEqual(Object.keys(request.postDataJSON()), ['message'])
      assert.equal(request.postDataJSON().message, '请继续解释合同风险')
      if (sendError) return reply(null, sendError)
      const userTurn = { turnId: 'u1', conversationId: 'c1', sequenceNumber: 3, role: 'USER', message: request.postDataJSON().message, status: 'COMPLETED' }
      const assistantTurn = { turnId: 'a2', conversationId: 'c1', sequenceNumber: 4, role: 'ASSISTANT', status: 'COMPLETED', message: JSON.stringify({ analysis: { summary: '合成继续分析结果', risk_level: 'unknown', issues: [], sources: [], recommendations: [] } }) }
      history.push(userTurn, assistantTurn)
      return reply({ userTurn, assistantTurn })
    }
    if (path === '/api/approvals/a1') {
      if (offline) return route.abort('failed')
      return readError ? reply(null, readError) : reply(responseOverride || approval())
    }
    if (path === '/api/approvals/a1/decision') {
      assert.equal(method, 'POST')
      const body = request.postDataJSON()
      assert.ok(['APPROVE', 'REJECT'].includes(body.decision))
      assert.ok(Object.keys(body).every(key => ['decision', 'comment'].includes(key)))
      if (gate) await gate
      if (decisionError) return reply(null, decisionError)
      state = responseOverride?.status || (body.decision === 'APPROVE' ? 'APPROVED' : 'REJECTED')
      history.push({ turnId: 'event2', conversationId: 'c1', sequenceNumber: 2, role: 'SYSTEM_EVENT', message: `APPROVAL_${state}`, responseReference: 'approval:a1', status: 'COMPLETED' })
      return reply(approval())
    }
    throw Error(`Unexpected API blocked: ${method} ${path}`)
  })
  const decisions = () => calls.filter(c => c.path.endsWith('/decision')).length
  const messages = () => calls.filter(c => c.method === 'POST' && c.path.endsWith('/messages')).length
  const dialog = () => page.getByRole('dialog')
  async function open() {
    await page.goto(`${base}/conversations/c1`)
    await page.getByRole('button', { name: '查看人工审核', exact: true }).click()
    await dialog().waitFor()
    await page.waitForFunction(() => document.getAnimations().every(animation => animation.playState !== 'running'))
  }
  async function stateVisible(status) { await page.locator(`[data-approval-status="${status}"]`).waitFor() }
  async function screenshot(name) { if (output) await page.screenshot({ path: `${output}/${viewport.width}-${name}.png`, animations: 'disabled' }) }
  await open(); await stateVisible('PENDING')
  assert.equal(await page.locator('#follow-up-message').isDisabled(), true)
  assert.equal(await dialog().getByText('关联风险记录编号', { exact: true }).count(), 0)
  await screenshot('pending')
  await page.locator('#approval-comment').fill('人工审计备注_ONLY')
  const before = decisions()
  gate = new Promise(resolve => { release = resolve })
  await dialog().getByRole('button', { name: '批准', exact: true }).click()
  await page.getByText('正在提交人工决定，请勿重复操作…').waitFor()
  assert.equal(await dialog().getByRole('button', { name: '批准', exact: true }).isDisabled(), true)
  assert.equal(await dialog().getByRole('button', { name: '拒绝', exact: true }).isDisabled(), true)
  await dialog().getByRole('button', { name: '批准', exact: true }).evaluate(el => { el.click(); el.click() })
  assert.equal(decisions(), before + 1)
  release(); gate = null
  await stateVisible('APPROVED')
  assert.equal(messages(), 0) // Approval never forces an Agent invocation.
  await page.locator('[data-turn-role="SYSTEM_EVENT"]').filter({ hasText: '审批已通过' }).waitFor()
  assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 0)
  await screenshot('approved')
  await dialog().getByRole('button', { name: '返回会话继续提问' }).click()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  await page.locator('#follow-up-message').fill('请继续解释合同风险')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await page.getByText('合成继续分析结果', { exact: true }).waitFor()
  assert.equal(messages(), 1)
  assert.equal(calls.filter(c => c.path.endsWith('/messages')).some(c => c.body?.includes('人工审计备注_ONLY')), false)
  await screenshot('continued')
  // Rejection is terminal for this approval, with no automatic message/retry.
  reset(); await open(); await stateVisible('PENDING')
  const beforeReject = messages()
  await dialog().getByRole('button', { name: '拒绝', exact: true }).click(); await stateVisible('REJECTED')
  await page.getByText('审核已拒绝，该操作不会继续执行。', { exact: false }).waitFor()
  assert.equal(messages(), beforeReject)
  assert.equal(await dialog().getByRole('button', { name: '批准', exact: true }).count(), 0)
  await screenshot('rejected')
  for (const status of ['CREATED', 'EXPIRED', 'CANCELLED']) {
    reset(status); await open(); await stateVisible(status)
    assert.equal(await dialog().getByRole('button', { name: '批准', exact: true }).count(), 0)
  }
  // Expiration returned by decision endpoint is never displayed as approved.
  reset(); await open(); await stateVisible('PENDING'); responseOverride = { status: 'EXPIRED' }
  await dialog().getByRole('button', { name: '批准', exact: true }).click(); await stateVisible('EXPIRED')
  // Uncertain decision keeps comment, forbids resubmission until a successful GET.
  reset(); decisionError = 502; await open(); await stateVisible('PENDING')
  await page.locator('#approval-comment').fill('保留备注')
  await dialog().getByRole('button', { name: '批准', exact: true }).click()
  await dialog().getByRole('alert').waitFor()
  assert.equal(await page.locator('#approval-comment').inputValue(), '保留备注')
  assert.equal(await dialog().getByRole('button', { name: '批准', exact: true }).count(), 0)
  const noRetry = decisions(); decisionError = 0; state = 'APPROVED'
  await dialog().getByRole('button', { name: '刷新审核状态' }).click(); await stateVisible('APPROVED')
  assert.equal(decisions(), noRetry)
  // Continuation failure preserves the already-approved decision and does not auto-retry.
  await dialog().getByRole('button', { name: '返回会话继续提问' }).click()
  await page.waitForFunction(() => !document.querySelector('#follow-up-message').disabled)
  sendError = 502
  await page.locator('#follow-up-message').fill('请继续解释合同风险')
  await page.getByRole('button', { name: '发送', exact: true }).click()
  await page.getByRole('alert').waitFor()
  assert.equal(await page.locator('#follow-up-message').inputValue(), '请继续解释合同风险')
  assert.equal(await page.getByRole('button', { name: '发送', exact: true }).isDisabled(), true)
  assert.equal(state, 'APPROVED'); assert.equal(decisions(), noRetry)
  for (const code of [403, 404, 409]) {
    reset(); decisionError = code; await open(); await stateVisible('PENDING')
    await dialog().getByRole('button', { name: '批准', exact: true }).click()
    await dialog().getByRole('alert').waitFor()
    assert.equal(await dialog().getByRole('button', { name: '批准', exact: true }).count(), 0)
  }
  for (const code of [403, 404]) {
    reset(); readError = code; await open(); await dialog().getByRole('alert').waitFor()
    assert.equal(await page.locator('[data-approval-status]').count(), 0)
  }
  reset(); offline = true; await open(); await dialog().getByRole('alert').waitFor()
  reset(); responseOverride = { ...approval(), conversationId: 'OTHER' }; await open(); await dialog().getByRole('alert').waitFor()
  reset(); noReference = true; const reads = calls.filter(c => c.path.startsWith('/api/approvals')).length
  await open(); await page.getByText('当前记录未提供可读取的审批引用。', { exact: false }).waitFor()
  assert.equal(calls.filter(c => c.path.startsWith('/api/approvals')).length, reads)
  // No raw responses or internal fields in review, and no horizontal overflow at desktop sizes.
  reset(); await open(); await stateVisible('PENDING')
  const body = await page.locator('body').innerText()
  assert.doesNotMatch(body, /RAW_STACK_SENTINEL|RAW_PROMPT_SENTINEL|INTERNAL_RUN_SENTINEL|Human Verified Evidence/)
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
  const box = await page.locator('.el-dialog').boundingBox()
  assert.ok(box.y >= 0 && box.y + box.height <= viewport.height)
  reset(); readError = 401; await page.goto(`${base}/conversations/c1`)
  await page.getByRole('button', { name: '查看人工审核', exact: true }).click(); await page.waitForURL(/\/login/)
  assert.deepEqual(errors, [])
  assert.equal(calls.some(c => c.path.startsWith('/api/agent') || (c.path.endsWith('/approvals') && c.method === 'POST')), false)
  console.log(`${viewport.width}x${viewport.height}: pending/approve/reject/duplicate/statuses/system-events/comment-isolation/guarded-continuation/errors/no-reference/identity/layout PASS; real model calls 0`)
  await context.close()
}
;(async () => { const browser = await chromium.launch({ headless: true }); try { for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) await run(browser, viewport) } finally { await browser.close() } })().catch(error => { console.error(error); process.exitCode = 1 })
