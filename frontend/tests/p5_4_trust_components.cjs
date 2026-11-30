const { test, before, after } = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const { createSSRApp, h } = require('vue')
const { renderToString } = require('@vue/server-renderer')
let server, Panel, Badge, parseReport, publicSourceDomain
before(async () => {
  const { createServer } = await import('vite')
  server = await createServer({ root: path.resolve(__dirname, '..'), server: { middlewareMode: true }, appType: 'custom', logLevel: 'silent' })
  Panel = (await server.ssrLoadModule('/src/components/EvidenceCitationPanel.vue')).default
  Badge = (await server.ssrLoadModule('/src/components/TrustStatusBadge.vue')).default
  parseReport = (await server.ssrLoadModule('/src/utils/legalReport.ts')).parseReport
  publicSourceDomain = (await server.ssrLoadModule('/src/utils/trustPresentation.ts')).publicSourceDomain
})
after(async () => { await server?.close() })

const source = { type: 'legal', citation_id: 'LC1', evidence_id: 'L1', article_id: 'synthetic-article',
  law_name: '合成法律来源', article_number: '第1条', status: 'active', source: '合成来源目录',
  version: 'v-fixture', effective_date: '2026-01-01', source_url: 'https://laws.example.org/path?token=QUERY_SECRET#FRAGMENT_SECRET',
  content_hash: 'a'.repeat(64), provider_response: 'PROVIDER_SENTINEL' }
const issue = { clause: '第12.3条', risk: '合成风险说明', severity: 'high', evidence: [
  { document_id: 'synthetic-document', filename: 'Synthetic.pdf', page: 12, chunk_index: 2, quote: 'UNVERIFIED_QUOTE_SENTINEL' },
], suggestion: '核对原文', legal_citation_ids: ['LC1'], requires_legal_evidence: true }
function report(issues = [issue], sources = [source]) {
  return parseReport(JSON.stringify({ summary: '合成报告', risk_level: 'high', issues, recommendations: [], sources,
    hidden_reasoning: 'HIDDEN_SENTINEL' }))
}
async function render(component, props) {
  const app = createSSRApp(component, props)
  app.component('el-button', { inheritAttrs: false, setup(_, { attrs, slots }) { return () => h('button', attrs, slots.default?.()) } })
  return renderToString(app)
}
async function panel(data = report()) {
  return render(Panel, { issue: data.issues[0], legalSources: data.sources, selectedEvidenceKey: null, evidenceActionMessage: () => '' })
}
test('missing verification hides inline quotation but P5.10 restores valid original-document navigation', async () => {
  const html = await panel()
  assert.match(html, /Synthetic.pdf/)
  assert.match(html, /第 12 页/)
  assert.match(html, /第12.3条/)
  assert.match(html, /引文未在此展开/)
  assert.doesNotMatch(html, /<button[^>]*disabled/)
  assert.doesNotMatch(html, /UNVERIFIED_QUOTE_SENTINEL|<blockquote/)
})
test('provider/hidden payload and URL secrets never appear; existing public provenance does', async () => {
  const html = await panel()
  assert.match(html, /LC1/)
  assert.match(html, /L1/)
  assert.match(html, /v-fixture/)
  assert.match(html, /laws.example.org/)
  assert.match(html, new RegExp('a'.repeat(64)))
  assert.doesNotMatch(html, /QUERY_SECRET|FRAGMENT_SECRET|PROVIDER_SENTINEL|HIDDEN_SENTINEL|https:\/\//)
})
test('source effectiveness and hash existence do not become verification or integrity PASS', async () => {
  const html = await panel()
  assert.match(html, /来源标记为现行/)
  assert.match(html.replace(/<[^>]*>/g, ''), /完整性验证：未提供/)
  assert.doesNotMatch(html, /PASS|Verified|Traceable/)
})
test('unrecognized verification metadata cannot unhide quotes or manufacture Evidence IDs', async () => {
  const injected = { ...issue, verification_status: 'VERIFIED', evidence: [{ ...issue.evidence[0], evidence_id: 'E999', verification_status: 'VERIFIED' }] }
  const html = await panel(report([injected], [{ ...source, verification_status: 'PASS' }]))
  assert.doesNotMatch(html, /E999|UNVERIFIED_QUOTE_SENTINEL|VERIFIED|PASS/)
})
test('missing evidence and citation are neutral empty states, not error traces', async () => {
  const html = await panel(report([{ ...issue, evidence: [], legal_citation_ids: [] }], []))
  assert.match(html, /当前风险未提供合同片段定位/)
  assert.match(html, /暂无可用法律依据/)
  assert.doesNotMatch(html, /role="alert"|stack|Exception/)
})
test('unmatched or ambiguous citations do not choose a trusted source', async () => {
  const missing = await panel(report([issue], []))
  assert.match(missing, /引用来源缺失/)
  const ambiguous = await panel(report([issue], [source, { ...source, article_number: '第2条' }]))
  assert.match(ambiguous, /来源记录不唯一/)
  assert.doesNotMatch(ambiguous, /v-fixture|合成来源目录/)
})
test('domain rendering rejects credentials, local addresses and executable schemes', () => {
  for (const value of ['javascript:alert(1)', 'https://user:pass@example.org', 'http://127.0.0.1', 'http://localhost', 'http://service.internal', 'not a URL']) {
    assert.equal(publicSourceDomain(value), undefined)
  }
  assert.equal(publicSourceDomain('https://laws.example.org/a?key=secret'), 'laws.example.org')
})
test('shared badge has no inferred success icon/state', async () => {
  const html = await render(Badge, { label: 'Evidence 验证' })
  assert.match(html, /未提供/)
  assert.doesNotMatch(html, /✓|PASS|Verified|success/)
})
