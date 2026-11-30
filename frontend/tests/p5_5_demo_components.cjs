const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, Highlights, Progress, Landing, topics, errorMessage
before(async () => {
  const { createServer } = await import('vite')
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  Highlights = (await server.ssrLoadModule('/src/components/ReportHighlights.vue')).default
  Progress = (await server.ssrLoadModule('/src/components/AnalysisProgress.vue')).default
  Landing = (await server.ssrLoadModule('/src/pages/Landing.vue')).default
  topics = await server.ssrLoadModule('/src/utils/followUpTopics.ts')
  errorMessage = (await server.ssrLoadModule('/src/utils/uiError.ts')).uiErrorMessage
})
after(async () => { await server?.close() })
async function render(component, props = {}) {
  const app = createSSRApp(component, props)
  app.component('router-link', { props: ['to'], setup(props, { slots }) { return () => h('a', { href: props.to }, slots.default?.()) } })
  return renderToString(app)
}
test('highlights preserve original order and values, not highest severity or a new score', async () => {
  const issues = Object.freeze(['low', 'high', 'unknown', 'critical'].map((severity, index) => Object.freeze({ clause: `Original-${index}`, severity })))
  const before = JSON.stringify(issues)
  const html = await render(Highlights, { issues })
  assert.ok(html.indexOf('Original-0') < html.indexOf('Original-1'))
  assert.ok(html.indexOf('Original-1') < html.indexOf('Original-2'))
  assert.doesNotMatch(html, /Original-3/)
  assert.match(html, /非新的优先级判断/)
  assert.equal(JSON.stringify(issues), before)
})
test('highlights do not fabricate issues for an empty report', async () => {
  assert.doesNotMatch(await render(Highlights, { issues: [] }), /<button|data-highlight-index/)
})
test('highlight text is escaped, not rendered as model HTML', async () => {
  const html = await render(Highlights, { issues: [{ clause: '<script>UNTRUSTED</script>', severity: 'low' }] })
  assert.doesNotMatch(html, /<script>/)
  assert.match(html, /&lt;script&gt;/)
})
test('pending and processing use the real task status, not synthetic completed steps', async () => {
  const pending = await render(Progress, { status: 'PENDING' })
  const processing = await render(Progress, { status: 'PROCESSING' })
  assert.match(pending, /合同已接收，等待分析/)
  assert.match(processing, /正在分析合同/)
  assert.equal((processing.match(/等待结果确认/g) || []).length, 4)
  assert.match(processing, /并非实时逐步完成记录/)
  assert.doesNotMatch(processing, /aria-valuenow|100%|finish_reason|legal_reasoner/)
})
test('landing uses the existing protected upload route and explicit demo boundaries', async () => {
  const html = await render(Landing)
  assert.match(html, /href="\/documents\/upload"/)
  assert.match(html, /需要登录/)
  assert.match(html, /流程示意/)
  assert.match(html, /不自动发送问题/)
  assert.doesNotMatch(html, /production ready|100% accurate|fully reliable|data-testid="overall-risk"/)
})
test('question shortcuts are public reading topics and preserve legacy deep links', () => {
  assert.deepEqual(topics.followUpTopics.map(item => item.id), ['risk', 'revision', 'buyer'])
  for (const item of topics.followUpTopics) assert.equal(topics.followUpReadingTopics[item.id], item.label)
  assert.ok(topics.followUpReadingTopics.party_a)
  assert.ok(topics.followUpReadingTopics.law)
  assert.ok(topics.followUpTopics.every(item => Object.keys(item).sort().join() === 'english,id,label'))
})
test('login display mapping never forwards server error payloads', () => {
  const value = errorMessage({ isAxiosError: true, response: { status: 500, data: { message: 'SERVER_TRACE_SENTINEL' } } }, '登录暂不可用')
  assert.equal(value, '登录暂不可用')
})
