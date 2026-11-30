const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, parser, api, http, Timeline, Evidence
before(async () => {
  const { createServer } = await import('vite')
  global.localStorage = { getItem: () => null }
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  parser = (await server.ssrLoadModule('/src/utils/followUpAnswer.ts')).parseFollowUpAnswer
  api = await server.ssrLoadModule('/src/api/conversations.ts')
  http = (await server.ssrLoadModule('/src/api/http.ts')).http
  Timeline = (await server.ssrLoadModule('/src/components/ConversationTimeline.vue')).default
  Evidence = (await server.ssrLoadModule('/src/components/EvidenceCitationPanel.vue')).default
})
after(async () => { delete global.localStorage; await server?.close() })
const answer = () => ({ response_type: 'follow_up_answer', answer: '该责任上限较低。建议条款不是现有原文。', status: 'COMPLETED', related_finding_id: 'task:47:issue:2', discussion: null,
  contract_references: [{ document_id: 'doc', filename: 'sample.pdf', page: 5, chunk_index: 4, quote: 'EXISTING_QUOTE', evidence_id: 'C1', clause: '第16条' }],
  legal_citations: [{ citation_id: 'LC1', law_name: '合成法律', article_number: '第1条', provider_response: 'SECRET_PAYLOAD' }], hidden_reasoning: 'SECRET_PAYLOAD' })
const turn = (role, id, message) => ({ turnId: id, conversationId: 'c1', sequenceNumber: role === 'USER' ? 1 : 2, role, message, status: 'COMPLETED', createdAt: '' })
async function render(component, props) {
  const app = createSSRApp(component, props)
  app.component('el-button', { props: ['disabled'], setup(p, { slots }) { return () => h('button', { disabled: p.disabled }, slots.default?.()) } })
  return renderToString(app)
}
test('natural answer allowlist excludes provider, prompt and raw metadata', () => {
  const parsed = parser(answer())
  assert.ok(parsed); assert.doesNotMatch(JSON.stringify(parsed), /SECRET_PAYLOAD|hidden_reasoning|provider_response/)
  assert.equal(parser({ analysis: { issues: [] } }), null)
  assert.equal(parser({ ...answer(), answer: 'a'.repeat(6401) }), null)
})
test('assistant shows natural text and lightweight source, not risk report cards', async () => {
  const html = await render(Timeline, { turns: [turn('ASSISTANT', 'a', JSON.stringify(answer()))], sending: false, evidenceActionMessage: () => '' })
  assert.match(html, /该责任上限较低/); assert.match(html, /查看合同原文/)
  assert.doesNotMatch(html, /SECRET_PAYLOAD|risk-summary|风险总览|EXISTING_QUOTE/)
})
test('browser submits only question and Finding identity', async () => {
  let config
  http.defaults.adapter = async c => { config = c; return { data: { data: { userTurn: turn('USER', 'u', '问题'), assistantTurn: turn('ASSISTANT', 'a', JSON.stringify(answer())) } }, status: 200, headers: {}, config: c } }
  await api.sendFollowUpMessage('c1', ' 问题 ', 2)
  assert.equal(config.url, '/conversations/c1/follow-up')
  assert.deepEqual(JSON.parse(config.data), { message: '问题', findingIndex: 2 })
  await assert.rejects(api.sendFollowUpMessage('c1', '问题', -1))
})
test('missing verification does not disable a valid original-document locator', async () => {
  const issue = { clause: '第16条', evidence: answer().contract_references, legal_citation_ids: [] }
  const html = await render(Evidence, { issue, legalSources: [], selectedEvidenceKey: null, evidenceActionMessage: () => '' })
  assert.match(html, /未提供验证状态/)
  assert.match(html, /<button[^>]*>查看合同原文<\/button>/)
  assert.doesNotMatch(html, /<button[^>]*disabled/)
  const unavailable = await render(Evidence, { issue, legalSources: [], selectedEvidenceKey: null, evidenceActionMessage: () => '引用文档与当前合同不匹配' })
  assert.match(unavailable, /disabled/)
})
test('task uses inline persisted conversation and keeps PDF locator wiring', () => {
  const source = fs.readFileSync(path.resolve(__dirname, '../src/pages/TaskDetail.vue'), 'utf8')
  assert.match(source, /label="合同智能问答" name="chat"/)
  assert.match(source, /@follow-up="openFollowUp"/)
  assert.match(source, /:highlight-quote="selectedEvidenceQuote"/)
  assert.doesNotMatch(source, /AgentWorkspace|ConversationEntry|单次问答/)
})
