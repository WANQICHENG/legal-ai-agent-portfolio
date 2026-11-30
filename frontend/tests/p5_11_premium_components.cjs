const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, Answer, Risk, Evidence
before(async () => {
  const { createServer } = await import('vite')
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  Answer = (await server.ssrLoadModule('/src/components/FollowUpMessage.vue')).default
  Risk = (await server.ssrLoadModule('/src/components/RiskItemCard.vue')).default
  Evidence = (await server.ssrLoadModule('/src/components/EvidenceCitationPanel.vue')).default
})
after(async () => { await server?.close() })
async function render(c, props) {
  const app = createSSRApp(c, props)
  app.component('el-button', { props: ['disabled'], setup(p, { slots }) { return () => h('button', { disabled: p.disabled }, slots.default?.()) } })
  return renderToString(app)
}
const evidence = { document_id: 'doc', filename: 'sample.pdf', page: 5, chunk_index: 4, quote: 'ACTUAL_RETRIEVED_TEXT <script>unsafe</script>', clause: '第16条', evidence_id: 'C1' }
const answer = { response_type: 'follow_up_answer', answer: '自然语言解释', status: 'COMPLETED', related_finding_id: null, discussion: null, contract_references: [evidence], legal_citations: [] }
test('natural answer has a readable heading, positions and honest empty legal state', async () => {
  const html = await render(Answer, { answer, evidenceActionMessage: () => '' })
  assert.match(html, /分析结果/); assert.match(html, /相关合同位置/); assert.match(html, /第 5 页/)
  assert.match(html, /暂无可用法律依据/); assert.doesNotMatch(html, /ACTUAL_RETRIEVED_TEXT|risk-item|风险总览/)
})
test('revision quotes only supplied contract text, escaped and collapsed, not fabricated original', async () => {
  const html = await render(Answer, { answer: { ...answer, answer: '以下为建议文本，不是合同现有原文，使用前请结合完整合同由专业人士审核。\n建议替换：合成建议。' }, evidenceActionMessage: () => '' })
  assert.match(html, /修改建议版本/); assert.match(html, /以下内容为修改建议，不是合同原文/)
  assert.match(html, /ACTUAL_RETRIEVED_TEXT/); assert.match(html, /&lt;script&gt;/)
  assert.doesNotMatch(html, /<script>|<details[^>]* open/)
})
test('missing locator offers owned original-file access without manufacturing evidence', async () => {
  const issue = { clause: '第16条', severity: 'high', risk: '风险', risk_category: 'LIABILITY_RISK', suggestion: '已有谈判建议', evidence: [], legal_citation_ids: [] }
  const html = await render(Risk, { issue, index: 0, legalSources: [], selectedEvidenceKey: null, evidenceActionMessage: () => '无法定位', canOpenOriginal: true })
  assert.match(html, /建议行动/); assert.match(html, /已有谈判建议/); assert.match(html, /不推测页码/)
  assert.match(html, /查看合同原文/); assert.doesNotMatch(html, /<button[^>]*disabled/)
})
test('technical details stay collapsed and no provider URL or fabricated status is rendered', async () => {
  const html = await render(Evidence, { issue: { clause: '第16条', evidence: [evidence], legal_citation_ids: ['LC1'] }, selectedEvidenceKey: null, evidenceActionMessage: () => '',
    legalSources: [{ citation_id: 'LC1', law_name: '合成测试法', article_number: '第1条', source: '离线测试来源', status: 'unknown', source_url: 'https://example.org/path?token=SECRET_SENTINEL', provider_response: 'PROVIDER_SENTINEL' }] })
  assert.match(html, /技术详情/); assert.match(html, /法律参考/)
  assert.doesNotMatch(html, /<details[^>]* open|SECRET_SENTINEL|PROVIDER_SENTINEL|Verified|PASS/)
})
