// Opt-in real local E2E. No mocks, upload, report rerun or stored credentials.
const assert = require('node:assert/strict')
const { chromium } = require('playwright')
const base = process.env.DEMO_URL || 'http://127.0.0.1:5173'
async function main() {
  assert.ok(process.env.DEMO_USERNAME && process.env.DEMO_PASSWORD)
  const task = process.env.DEMO_TASK_ID || '47', finding = Number(process.env.DEMO_FINDING_INDEX || '2')
  const browser = await chromium.launch({ headless: true })
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } })
    const errors = []; page.on('pageerror', () => errors.push('pageerror'))
    page.setDefaultTimeout(30000)
    await page.goto(base + '/login')
    await page.getByPlaceholder('请输入用户名').fill(process.env.DEMO_USERNAME)
    await page.locator('input[autocomplete="current-password"]').fill(process.env.DEMO_PASSWORD)
    await page.getByRole('button', { name: '登录', exact: true }).click()
    await page.waitForURL(url => url.pathname !== '/login')
    console.log('REAL_LOGIN PASS')
    await page.goto(base + '/tasks/' + task)
    const item = page.locator(`[data-finding-index="${finding}"]`)
    await item.locator(':scope > summary').click()
    const source = item.getByRole('button', { name: '查看合同原文', exact: true }).first()
    await source.click()
    await page.locator('.pdf-highlight').first().waitFor()
    assert.match(await page.locator('.page-count').innerText(), /第 5 \//)
    console.log('REAL_ORIGINAL_PDF PASS page=5 highlight=true')
    await item.getByRole('button', { name: '继续询问', exact: true }).click()
    await page.locator('#inline-question:enabled').waitFor()
    assert.equal(new URL(page.url()).pathname, '/tasks/' + task)
    await page.getByTestId('active-discussion').getByText(/责任限制/).first().waitFor()
    if (process.env.DEMO_READ_ONLY === '1') {
      for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
        await page.setViewportSize(viewport)
        await page.getByTestId('inline-chat').scrollIntoViewIfNeeded()
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
        if (process.env.DEMO_SCREENSHOTS) await page.screenshot({ path: `${process.env.DEMO_SCREENSHOTS}/${viewport.width}-readonly.png` })
      }
      assert.equal(errors.length, 0)
      console.log('P510_READ_ONLY_UI PASS; no follow-up, model or retrieval request')
      return
    }
    const before = await page.locator('[data-turn-role="ASSISTANT"]').count()
    const questions = ['这个责任限制条款有什么问题？', '那如果我是甲方应该怎么改？', '给我一个可以直接替换的版本。']
    for (const [index, question] of questions.entries()) {
      await page.locator('#inline-question').fill(question)
      const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/follow-up') && r.request().method() === 'POST', { timeout: 180000 })
      await page.getByRole('button', { name: '发送', exact: true }).click()
      const result = await response
      console.log('REAL_ROUND', index + 1, 'HTTP', result.status())
      assert.equal(result.status(), 200, 'Follow-up service failed')
      const envelope = await result.json(), data = envelope.data
      const answer = JSON.parse(data.assistantTurn.message)
      assert.equal(answer.response_type, 'follow_up_answer')
      assert.equal(answer.related_finding_id, `task:${task}:issue:${finding}`)
      assert.equal(answer.status, 'COMPLETED')
      assert.equal(answer.analysis, undefined); assert.equal(answer.issues, undefined)
      assert.match(answer.answer, /责任|赔偿/)
      if (index === 1) assert.match(answer.answer, /甲方/)
      if (index === 2) { assert.match(answer.answer, /建议文本，不是合同现有原文/); assert.match(answer.answer, /条|赔偿/); }
      assert.ok(answer.contract_references.some(e => e.page === 5))
      assert.ok(answer.contract_references.every(e => e.verification_status == null))
      console.log('REAL_ANSWER', JSON.stringify({ round: index + 1, run_id: data.assistantTurn.agentRunId,
        chars: answer.answer.length, same_finding: true, contract_refs: answer.contract_references.length,
        legal_refs: answer.legal_citations.length, natural_language: true, revision_labeled: index === 2 }))
      await page.locator('#inline-question:enabled').waitFor()
    }
    await page.reload()
    await page.locator('#inline-question:enabled').waitFor()
    assert.equal(await page.locator('[data-turn-role="ASSISTANT"]').count(), before + 3)
    await page.getByTestId('active-discussion').getByText(/责任限制/).first().waitFor()
    console.log('REAL_RELOAD_HISTORY PASS')
    await page.locator('#inline-question').fill('合同原文在哪里？')
    const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith('/follow-up') && r.request().method() === 'POST', { timeout: 180000 })
    await page.getByRole('button', { name: '发送', exact: true }).click()
    assert.equal((await response).status(), 200)
    await page.locator('#inline-question:enabled').waitFor()
    await page.locator('[data-turn-role="ASSISTANT"]').last().getByRole('button', { name: '查看合同原文', exact: true }).first().click()
    await page.locator('.pdf-highlight').first().waitFor()
    assert.match(await page.locator('.page-count').innerText(), /第 5 \//)
    console.log('REAL_CHAT_PDF_LOCATOR PASS page=5 highlight=true')
    for (const viewport of [{ width: 1920, height: 1080 }, { width: 1366, height: 768 }]) {
      await page.setViewportSize(viewport)
      await page.getByTestId('inline-chat').scrollIntoViewIfNeeded()
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Horizontal overflow')
      if (process.env.DEMO_SCREENSHOTS) await page.screenshot({ path: `${process.env.DEMO_SCREENSHOTS}/${viewport.width}-inline-chat.png` })
    }
    assert.equal(errors.length, 0)
    console.log('P510_REAL_E2E PASS')
  } finally { await browser.close() }
}
main().catch(error => { console.error('P510_REAL_E2E BLOCKED', error.message); process.exitCode = 1 })
