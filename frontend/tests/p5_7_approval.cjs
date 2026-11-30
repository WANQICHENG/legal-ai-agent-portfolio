const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, api, http, presentation, Timeline
const originalStorage = global.localStorage
before(async () => {
  global.localStorage = { getItem: () => null }
  const { createServer } = await import('vite')
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  api = await server.ssrLoadModule('/src/api/approvals.ts')
  http = (await server.ssrLoadModule('/src/api/http.ts')).http
  presentation = await server.ssrLoadModule('/src/utils/approvalPresentation.ts')
  Timeline = (await server.ssrLoadModule('/src/components/ConversationTimeline.vue')).default
})
after(async () => { global.localStorage = originalStorage; await server?.close() })
const approval = { approvalId: 'a1', conversationId: 'c1', status: 'PENDING', requestedAction: 'FURTHER_ANALYSIS', findingId: null, createdAt: '2026-09-03T12:00:00', expiresAt: null, decidedAt: null }
function adapter(data, capture = () => {}) { http.defaults.adapter = async config => { capture(config); return { data: { data }, status: 200, statusText: 'OK', headers: {}, config } } }
test('existing GET is scoped to approval and conversation; extra internal fields dropped', async () => {
  let request
  adapter({ ...approval, agentRunId: 'INTERNAL', prompt: 'HIDDEN' }, config => { request = config })
  const result = await api.getApproval('a1', 'c1')
  assert.equal(request.url, '/approvals/a1')
  assert.deepEqual(result, approval)
})
for (const decision of ['APPROVE', 'REJECT']) test(`${decision} uses existing decision API with audit-only comment`, async () => {
  let request
  adapter({ ...approval, status: decision === 'APPROVE' ? 'APPROVED' : 'REJECTED' }, config => { request = config })
  await api.decideApproval('a1', 'c1', decision, '  人工备注  ')
  assert.equal(request.url, '/approvals/a1/decision')
  assert.equal(request.method, 'post')
  assert.deepEqual(JSON.parse(request.data), { decision, comment: '人工备注' })
  assert.doesNotMatch(request.data, /message|prompt|agent_run_id|evidence|citation/)
})
test('invalid decision and oversized comment never send', async () => {
  let count = 0; adapter(approval, () => { count++ })
  await assert.rejects(api.decideApproval('a1', 'c1', 'CONTINUE', ''))
  await assert.rejects(api.decideApproval('a1', 'c1', 'APPROVE', 'x'.repeat(501)))
  assert.equal(count, 0)
})
test('wrong identity and unknown state fail closed', async () => {
  for (const change of [{ conversationId: 'other' }, { approvalId: 'other' }, { status: 'TRUSTED' }]) {
    adapter({ ...approval, ...change }); await assert.rejects(api.getApproval('a1', 'c1'))
  }
})
test('only completed approval SYSTEM_EVENT references are discovery inputs', () => {
  const event = { role: 'SYSTEM_EVENT', status: 'COMPLETED', conversationId: 'c1', sequenceNumber: 1, message: 'APPROVAL_REQUESTED', responseReference: 'approval:a1' }
  assert.equal(presentation.latestApprovalReference([event], 'c1'), 'a1')
  for (const change of [{ role: 'ASSISTANT' }, { status: 'RUNNING' }, { conversationId: 'other' }, { message: 'UNKNOWN' }, { responseReference: 'approval:../secret' }]) {
    assert.equal(presentation.latestApprovalReference([{ ...event, ...change }], 'c1'), null)
  }
  assert.equal(presentation.latestApprovalReference([event, { ...event, sequenceNumber: 3, responseReference: 'approval:a2' }], 'c1'), 'a2')
})
test('all six existing statuses have product labels; actions and dates are allowlisted', () => {
  assert.deepEqual(Object.keys(presentation.approvalStatusLabels).sort(), ['APPROVED', 'CANCELLED', 'CREATED', 'EXPIRED', 'PENDING', 'REJECTED'])
  assert.equal(presentation.approvalActionLabel('RAW_TRACE'), '操作信息未提供')
  assert.equal(presentation.approvalDate('RAW_TRACE'), '未提供')
})
test('HTTP and network errors never render backend payloads', () => {
  for (const status of [401, 403, 404, 409, 400, 422, 500, 502, undefined]) {
    assert.doesNotMatch(presentation.approvalError({ isAxiosError: true, response: { status, data: { message: 'RAW_STACK_SENTINEL' } } }), /RAW_STACK/)
  }
  assert.match(presentation.approvalError({ isAxiosError: true, response: { status: 409 } }), /已处理/)
})
test('approval events are system cards, never assistant or user messages', async () => {
  const app = createSSRApp(Timeline, { sending: false, turns: ['APPROVAL_REQUESTED', 'APPROVAL_APPROVED', 'APPROVAL_REJECTED'].map((message, i) => ({ role: 'SYSTEM_EVENT', message, turnId: String(i), status: 'COMPLETED', sequenceNumber: i })) })
  for (const name of ['el-card', 'el-tag', 'el-button', 'el-empty']) app.component(name, { setup(_, { slots }) { return () => h('div', slots.default?.()) } })
  const html = await renderToString(app)
  assert.equal((html.match(/data-turn-role="SYSTEM_EVENT"/g) || []).length, 3)
  assert.doesNotMatch(html, /assistant-turn|user-turn|Legal Assistant/)
})
