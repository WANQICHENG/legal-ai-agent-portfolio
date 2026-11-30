const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const ts = require('typescript')
const source = fs.readFileSync(path.join(__dirname, '../src/utils/riskPresentation.ts'), 'utf8')
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText
const presentation = {}
new Function('exports', compiled)(presentation)
const { categoryDistribution } = presentation

test('counts only existing categories without mutating issues or inferring severity', () => {
  const issues = Object.freeze([
    Object.freeze({ risk_category: 'PAYMENT', severity: 'low' }),
    Object.freeze({ risk_category: 'TERMINATION', severity: 'high' }),
    Object.freeze({ risk_category: 'PAYMENT', severity: 'critical' }),
  ])
  const before = JSON.stringify(issues)
  const groups = categoryDistribution(issues)
  assert.deepEqual(groups.map(x => [x.category, x.count]), [['PAYMENT', 2], ['TERMINATION', 1]])
  assert.equal(groups[0].percent, 2 / 3 * 100)
  assert.equal(JSON.stringify(issues), before)
  assert.ok(groups.every(x => !('severity' in x) && !('risk_level' in x)))
})
test('missing categories are visibly missing, not inferred from risk wording', () => {
  const groups = categoryDistribution([{ risk: 'payment risk' }, { risk_category: null }])
  assert.equal(groups.length, 1)
  assert.equal(groups[0].category, null)
  assert.equal(groups[0].count, 2)
  assert.equal(groups[0].label, '未分类（报告未提供）')
})
test('empty findings yield no fabricated taxonomy or counts', () => {
  assert.deepEqual(categoryDistribution([]), [])
})
test('unknown and case-distinct category values remain unchanged', () => {
  const groups = categoryDistribution([{ risk_category: 'PAYMENT' }, { risk_category: 'payment' }, { risk_category: 'existing-unfamiliar-value' }])
  assert.deepEqual(groups.map(x => x.category), ['PAYMENT', 'payment', 'existing-unfamiliar-value'])
})
test('large lists keep exact totals and finite display percentages', () => {
  const groups = categoryDistribution(Array.from({ length: 2000 }, (_, i) => ({ risk_category: i % 2 ? 'PAYMENT' : null })))
  assert.equal(groups.reduce((sum, x) => sum + x.count, 0), 2000)
  assert.ok(groups.every(x => x.percent === 50))
})
