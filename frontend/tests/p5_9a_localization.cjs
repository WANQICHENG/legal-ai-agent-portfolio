const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const source = fs.readFileSync(path.join(__dirname, '../src/utils/riskPresentation.ts'), 'utf8')
const exportsObject = {}
new Function('exports', ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText)(exportsObject)
const { riskCategoryLabel, categoryDistribution } = exportsObject
test('Chinese category labels preserve exact internal keys and counts', () => {
  const categories = ['SERVICE_SUSPENSION_RISK', 'AUTO_RENEWAL_RISK', 'LIABILITY_RISK']
  assert.deepEqual(categories.map(riskCategoryLabel), ['服务暂停风险', '自动续期风险', '责任限制风险'])
  const issues = Object.freeze(categories.map(risk_category => Object.freeze({ risk_category })))
  assert.deepEqual(categoryDistribution(issues).map(g => g.category), categories)
  assert.ok(categoryDistribution(issues).every(g => g.count === 1))
})
test('unknown categories never leak internal strings or imply a new risk judgment', () => {
  assert.equal(riskCategoryLabel('INTERNAL_UNKNOWN'), '其他风险（报告分类）')
  assert.equal(riskCategoryLabel('__proto__'), '其他风险（报告分类）')
  assert.equal(riskCategoryLabel(null), '未分类（报告未提供）')
})
test('public pages no longer advertise English product labels or generated trust', () => {
  for (const file of ['pages/Landing.vue', 'pages/Login.vue', 'pages/ConversationDetail.vue', 'components/EvidenceCitationPanel.vue', 'components/ConversationTimeline.vue']) {
    const s = fs.readFileSync(path.join(__dirname, '../src', file), 'utf8')
    assert.doesNotMatch(s, /Legal AI Agent|No verified evidence attached|No verified citation available|>Legal Assistant|>HUMAN REVIEW/)
  }
})
