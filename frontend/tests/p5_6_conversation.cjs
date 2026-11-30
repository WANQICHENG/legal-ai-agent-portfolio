const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, presentation, api, http, Timeline
const originalStorage = global.localStorage
before(async () => {
  global.localStorage = { getItem: () => null }
  const { createServer } = await import('vite')
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  api = await server.ssrLoadModule('/src/api/conversations.ts')
  http = (await server.ssrLoadModule('/src/api/http.ts')).http
  presentation = await server.ssrLoadModule('/src/utils/conversationPresentation.ts')
  Timeline = (await server.ssrLoadModule('/src/components/ConversationTimeline.vue')).default
})
after(async () => { global.localStorage = originalStorage; await server?.close() })
function turn(role, id, message = 'Synthetic final text') { return { turnId: id, conversationId: 'c/1', sequenceNumber: id === 'u' ? 1 : 2, role, message, status: 'COMPLETED', createdAt: '' } }
async function timeline(turns) {
  const app = createSSRApp(Timeline, { turns, sending: false })
  for (const name of ['el-card', 'el-tag', 'el-button', 'el-empty']) app.component(name, { setup(_, { slots }) { return () => h('div', [slots.header?.(), slots.default?.()]) } })
  return renderToString(app)
}
test('send uses existing message endpoint with only trimmed user text, never UI context', async () => {
  let request
  http.defaults.adapter = async config => { request = config; return { data: { data: { userTurn: turn('USER', 'u'), assistantTurn: turn('ASSISTANT', 'a'), response: { hidden_reasoning: 'HIDDEN' } } }, status: 200, statusText: 'OK', headers: {}, config } }
  const result = await api.sendConversationMessage('c/1', '  用户明确输入  ')
  assert.equal(request.url, '/conversations/c%2F1/messages')
  assert.deepEqual(JSON.parse(request.data), { message: '用户明确输入' })
  assert.equal(request.timeout, 180000)
  assert.deepEqual(Object.keys(result).sort(), ['assistantTurn', 'userTurn'])
})
test('empty and oversized input cannot trigger a request', async () => {
  let count = 0; http.defaults.adapter = async () => { count++; throw Error('must not call') }
  await assert.rejects(api.sendConversationMessage('c/1', '  '))
  await assert.rejects(api.sendConversationMessage('c/1', 'a'.repeat(8001)))
  assert.equal(count, 0)
})
test('wrong-conversation response fails closed', async () => {
  http.defaults.adapter = async config => ({ data: { data: { userTurn: { ...turn('USER', 'u'), conversationId: 'other' }, assistantTurn: turn('ASSISTANT', 'a') } }, status: 200, statusText: 'OK', headers: {}, config })
  await assert.rejects(api.sendConversationMessage('c/1', 'question'))
})
test('task bootstrap passes only path identity, not client risk metadata', async () => {
  let request
  http.defaults.adapter = async config => { request = config; return { data: { data: { conversationId: 'created' } }, status: 200, statusText: 'OK', headers: {}, config } }
  assert.equal((await api.createTaskConversation('7')).conversationId, 'created')
  assert.equal(request.url, '/tasks/7/conversations'); assert.equal(request.data, undefined)
})
test('timeline merges server identities without duplicate turns or altered sequence', () => {
  const first = turn('USER', 'u'), second = turn('ASSISTANT', 'a')
  assert.deepEqual(presentation.mergeConversationTurns([first], [second, first]).map(t => t.turnId), ['u', 'a'])
})
test('user text is escaped and system events are never assistant answers', async () => {
  const html = await timeline([turn('USER', 'u', '<script>unsafe</script>'), turn('SYSTEM_EVENT', 'event', 'APPROVAL_REQUESTED')])
  assert.match(html, /&lt;script&gt;/); assert.doesNotMatch(html, /<script>/)
  assert.match(html, /system-turn/); assert.match(html, /已提出审批请求/)
  assert.doesNotMatch(html, /assistant-turn/)
})
test('assistant renders structured final report, never raw provider output', async () => {
  const message = JSON.stringify({ analysis: { summary: 'FINAL_REPORT_SUMMARY', risk_level: 'unknown', issues: [], sources: [], recommendations: [] }, hidden_reasoning: 'HIDDEN_SENTINEL' })
  assert.match(await timeline([turn('ASSISTANT', 'a', message)]), /FINAL_REPORT_SUMMARY/)
  assert.doesNotMatch(await timeline([turn('ASSISTANT', 'a', message)]), /HIDDEN_SENTINEL/)
  assert.doesNotMatch(await timeline([turn('ASSISTANT', 'a', 'RAW_PROVIDER_SENTINEL')]), /RAW_PROVIDER_SENTINEL/)
})
test('unrecognized events and service errors do not disclose internal payloads', () => {
  assert.equal(presentation.systemEventLabel('RAW_SYSTEM_SENTINEL'), '会话状态已更新')
  for (const status of [401, 403, 404, 409, 500, 502, 503]) {
    assert.doesNotMatch(presentation.conversationError({ isAxiosError: true, response: { status, data: { message: 'RAW_TRACE_SENTINEL' } } }), /SENTINEL/)
  }
})
test('fixed follow-ups are ordinary visible text, not an action or prompt payload', () => {
  assert.deepEqual([...presentation.followUpSuggestions], ['为什么这是风险？', '合同原文在哪里？', '中国法律依据是什么？', '帮我修改这个条款'])
  assert.equal(presentation.validMessage('  '), false)
})
