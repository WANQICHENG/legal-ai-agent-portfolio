// P5.11 deterministic UI-only audit. Every API is intercepted; no external model or real data.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
async function main() {
  const browser = await chromium.launch({ headless: true })
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
    await page.addInitScript(() => localStorage.setItem('legal_ai_token', 'synthetic-ui-session'))
    const turns = [], errors = []; let posts = 0, fail = false, status = 'ACTIVE'
    page.on('pageerror', () => errors.push('pageerror'))
    const report = { summary: '合成测试报告', risk_level: 'high', sources: [], recommendations: [], issues: [
      { clause: '第16条 责任限制', risk: '合成风险', severity: 'high', risk_category: 'LIABILITY_RISK', evidence: [], suggestion: '核对原文' },
      { clause: '第2条 付款', risk: '合成风险', severity: 'medium', risk_category: 'PAYMENT_RISK', evidence: [], suggestion: '核对原文' }] }
    await page.route(url => url.pathname.startsWith('/api/'), async route => {
      const req = route.request(), p = new URL(req.url()).pathname
      const reply = (data, code = 200) => route.fulfill({ status: code, contentType: 'application/json', body: JSON.stringify({ code, data, message: code === 200 ? 'success' : 'INTERNAL_TRACE_SENTINEL' }) })
      if (p === '/api/review-options') return reply({ skills: [], review_modes: [] })
      if (p === '/api/documents') return reply([{ id: 7, documentId: 'doc', taskId: 7, filename: '合成合同.txt', status: 'SUCCESS' }])
      if (p === '/api/tasks/7') return reply({ id: 7, status: 'SUCCESS', result: JSON.stringify({ analysis: report }) })
      if (p === '/api/tasks/7/conversations') return reply([{ conversationId: 'c1', status, updatedAt: '' }])
      if (p === '/api/conversations/c1') return reply({ conversationId: 'c1', taskId: 7, documentId: 7, status })
      if (p === '/api/conversations/c1/messages') return reply(turns)
      if (p === '/api/conversations/c1/follow-up') {
        posts++
        const body = req.postDataJSON()
        assert.deepEqual(Object.keys(body).sort(), ['findingIndex', 'message'])
        assert.equal(body.findingIndex, 0)
        if (fail) return reply(null, 502)
        const answer = { response_type: 'follow_up_answer', answer: '这是针对责任限制的自然语言回答。', status: 'COMPLETED',
          discussion: { finding_id: 'task:7:issue:0', finding_index: 0, clause: '第16条 责任限制', risk_category: 'LIABILITY_RISK', severity: 'high' },
          related_finding_id: 'task:7:issue:0', contract_references: [], legal_citations: [] }
        const user = { conversationId: 'c1', turnId: 'u' + posts, sequenceNumber: turns.length + 1, role: 'USER', message: body.message, status: 'COMPLETED' }
        const assistant = { conversationId: 'c1', turnId: 'a' + posts, sequenceNumber: turns.length + 2, role: 'ASSISTANT', message: JSON.stringify(answer), status: 'COMPLETED' }
        turns.push(user, assistant)
        await new Promise(resolve => setTimeout(resolve, 250))
        return reply({ userTurn: user, assistantTurn: assistant })
      }
      throw new Error('Unexpected API was blocked')
    })
    await page.goto((process.env.DEMO_URL || 'http://127.0.0.1:5173') + '/tasks/7')
    await page.locator('[data-finding-index="0"]').getByRole('button', { name: '继续询问', exact: true }).click()
    await page.locator('#inline-question:enabled').waitFor()
    assert.equal(new URL(page.url()).pathname, '/tasks/7')
    assert.equal(posts, 0)
    await page.getByRole('button', { name: '为什么这个条款有风险？', exact: true }).click()
    assert.equal(posts, 0)
    assert.equal(await page.locator('#inline-question').inputValue(), '为什么这个条款有风险？')
    await page.getByRole('button', { name: '发送', exact: true }).click()
    assert.equal(await page.locator('#inline-question').isDisabled(), true)
    await page.locator('#inline-question:enabled').waitFor()
    assert.equal(posts, 1)
    assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 1)
    assert.equal(await page.locator('.inline-chat .risk-item').count(), 0)
    await page.getByRole('button', { name: '生成修改版本', exact: true }).click()
    assert.match(await page.locator('#inline-question').inputValue(), /可以直接替换/)
    assert.equal(posts, 1, 'Revision shortcut must not auto-send')
    await page.getByRole('tab', { name: '风险报告', exact: true }).click()
    const other = page.locator('[data-finding-index="1"]')
    await other.locator(':scope > summary').click()
    await other.getByRole('button', { name: '继续询问', exact: true }).click()
    assert.equal(await page.getByRole('button', { name: '生成修改版本', exact: true }).count(), 0, 'Old Finding must not drive the new revision shortcut')
    await page.getByRole('tab', { name: '风险报告', exact: true }).click()
    await page.locator('[data-finding-index="0"]').getByRole('button', { name: '继续询问', exact: true }).click()
    await page.locator('#inline-question').fill('失败后保留草稿')
    fail = true
    await page.getByRole('button', { name: '发送', exact: true }).click()
    await page.locator('.inline-error').waitFor()
    assert.equal(await page.locator('#inline-question').inputValue(), '失败后保留草稿')
    assert.doesNotMatch(await page.locator('.inline-error').innerText(), /INTERNAL_TRACE_SENTINEL/)
    assert.equal(posts, 2)
    fail = false
    await page.getByRole('button', { name: '刷新记录', exact: true }).click()
    await page.locator('#inline-question:enabled').waitFor()
    await page.getByRole('tab', { name: '风险报告', exact: true }).click()
    await page.getByRole('tab', { name: '合同智能问答', exact: true }).click()
    assert.equal(await page.locator('#inline-question').inputValue(), '失败后保留草稿')
    await page.reload()
    await page.locator('#inline-question:enabled').waitFor()
    assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), 1)
    assert.match(await page.getByTestId('active-discussion').innerText(), /责任限制/)
    status = 'WAITING_APPROVAL'
    await page.getByRole('button', { name: '刷新记录', exact: true }).click()
    await page.locator('.approval-state').waitFor()
    assert.equal(await page.locator('#inline-question').isDisabled(), true)
    assert.equal(posts, 2)
    assert.equal(errors.length, 0)
    console.log('P511_DETERMINISTIC_UI PASS: inline, no auto-send, draft, reload, approval, no duplicate/report')
  } finally { await browser.close() }
}
main().catch(error => { console.error('P511_DETERMINISTIC_UI FAIL', error.message); process.exitCode = 1 })
