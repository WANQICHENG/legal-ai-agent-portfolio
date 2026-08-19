<script setup lang="ts">
import { computed, ref } from 'vue'

import type {
  ContractEvidence,
  LegalRiskLevel,
  LegalRiskReport,
} from '@/types/api'

type TagType = 'danger' | 'warning' | 'success' | 'info'

interface RiskPresentation {
  label: string
  code: string
  tagType: TagType
  color: string
}

const props = defineProps<{
  report: LegalRiskReport
  selectedEvidenceKey: string | null
  evidenceActionMessage: (evidence: ContractEvidence) => string
}>()

const emit = defineEmits<{
  viewSource: [evidence: ContractEvidence]
}>()

const riskPresentations: Record<LegalRiskLevel, RiskPresentation> = {
  critical: { label: '严重风险', code: 'CRITICAL', tagType: 'danger', color: '#dc2626' },
  high: { label: '高风险', code: 'HIGH', tagType: 'danger', color: '#e05252' },
  medium: { label: '中风险', code: 'MEDIUM', tagType: 'warning', color: '#d97706' },
  low: { label: '低风险', code: 'LOW', tagType: 'success', color: '#16a34a' },
  unknown: { label: '待评估', code: 'UNKNOWN', tagType: 'info', color: '#64748b' },
}

const expandedEvidence = ref<Set<string>>(new Set())
const sourcesExpanded = ref(false)
const overallRisk = computed(() => riskPresentations[props.report.risk_level])
const severityDistribution = computed(() => ({
  high: props.report.issues.filter(
    (issue) => issue.severity === 'critical' || issue.severity === 'high',
  ).length,
  medium: props.report.issues.filter((issue) => issue.severity === 'medium').length,
  low: props.report.issues.filter((issue) => issue.severity === 'low').length,
}))

function formatEvidencePage(page: number | null): string {
  if (page === null) return '页码不可用'
  return page < 1 ? '页码无效' : `第 ${page} 页`
}

function formatRiskNumber(index: number): string {
  return String(index + 1).padStart(2, '0')
}

function evidenceKey(evidence: ContractEvidence): string {
  return `${evidence.document_id}:${evidence.page ?? 'none'}:${evidence.chunk_index}:${evidence.quote}`
}

function isEvidenceExpanded(evidence: ContractEvidence): boolean {
  return expandedEvidence.value.has(evidenceKey(evidence))
}
function shouldCollapseEvidence(evidence: ContractEvidence): boolean {
  return evidence.quote.length > 120
}


function toggleEvidence(evidence: ContractEvidence) {
  const next = new Set(expandedEvidence.value)
  const key = evidenceKey(evidence)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  expandedEvidence.value = next
}

function canViewEvidence(evidence: ContractEvidence): boolean {
  return props.evidenceActionMessage(evidence) === ''
}
</script>

<template>
  <div class="legal-risk-report-panel">
    <el-card
      shadow="never"
      class="content-card overview-card"
      :style="{ '--risk-color': overallRisk.color }"
    >
      <div class="overview-layout">
        <div class="overall-risk">
          <p class="section-kicker">总体风险评估</p>
          <div class="overall-risk-title">
            <span class="risk-dot" aria-hidden="true"></span>
            <strong>{{ overallRisk.label }}</strong>
            <el-tag :type="overallRisk.tagType" effect="light">{{ overallRisk.code }}</el-tag>
          </div>
          <p>共识别 <strong>{{ report.issues.length }}</strong> 项需要关注的合同风险</p>
        </div>
        <div class="risk-distribution" aria-label="风险严重程度分布">
          <div><span class="distribution-dot high"></span><span>高风险</span><strong>{{ severityDistribution.high }}</strong></div>
          <div><span class="distribution-dot medium"></span><span>中风险</span><strong>{{ severityDistribution.medium }}</strong></div>
          <div><span class="distribution-dot low"></span><span>低风险</span><strong>{{ severityDistribution.low }}</strong></div>
        </div>
      </div>
    </el-card>

    <el-card shadow="never" class="content-card report-section">
      <template #header><div class="section-title"><span></span><h2>审查摘要</h2></div></template>
      <p class="summary-text">{{ report.summary }}</p>
    </el-card>

    <el-card
      v-if="report.recommendations.length"
      shadow="never"
      class="content-card report-section"
    >
      <template #header><div class="section-title"><span></span><h2>优先建议</h2></div></template>
      <ul class="recommendation-list">
        <li
          v-for="(recommendation, index) in report.recommendations"
          :key="`${index}-${recommendation}`"
        >
          <span>{{ index + 1 }}</span>
          <p>{{ recommendation }}</p>
        </li>
      </ul>
    </el-card>

    <section class="report-section">
      <div class="section-heading">
        <div class="section-title"><span></span><h2>风险事项</h2></div>
        <el-tag type="info" effect="plain">共 {{ report.issues.length }} 项</el-tag>
      </div>
      <el-empty
        v-if="!report.issues.length"
        description="当前证据范围内未发现经验证支持的风险事项"
      />
      <div v-else class="issue-list">
        <el-card
          v-for="(issue, index) in report.issues"
          :key="`${index}-${issue.clause}`"
          shadow="never"
          class="issue-card"
        >
          <template #header>
            <div class="issue-header">
              <div class="issue-heading-copy">
                <span class="issue-number">风险 {{ formatRiskNumber(index) }}</span>
                <h3>{{ issue.clause }}</h3>
              </div>
              <el-tag :type="riskPresentations[issue.severity].tagType">
                {{ riskPresentations[issue.severity].label }}
              </el-tag>
            </div>
          </template>
          <div class="issue-content">
            <section class="report-text-block">
              <h4>风险说明</h4>
              <p>{{ issue.risk }}</p>
            </section>
            <section class="report-text-block evidence-block">
              <h4>合同证据</h4>
              <div v-if="issue.evidence.length" class="evidence-list">
                <article
                  v-for="evidence in issue.evidence"
                  :key="evidenceKey(evidence)"
                  class="citation-item"
                  :class="{ 'is-active': selectedEvidenceKey === evidenceKey(evidence) }"
                >
                  <div class="citation-topline">
                    <div class="citation-heading">
                      <span aria-hidden="true">📄</span>
                      <strong>{{ evidence.filename }}</strong>
                      <span>· {{ formatEvidencePage(evidence.page) }}</span>
                    </div>
                    <div class="citation-actions">
                      <el-tag
                        v-if="selectedEvidenceKey === evidenceKey(evidence)"
                        type="primary"
                        effect="light"
                        size="small"
                      >
                        正在查看
                      </el-tag>
                      <el-button
                        type="primary"
                        link
                        :disabled="!canViewEvidence(evidence)"
                        @click="emit('viewSource', evidence)"
                      >
                        查看原文
                      </el-button>
                    </div>
                  </div>
                  <p class="citation-location">Chunk #{{ evidence.chunk_index }}</p>
                  <blockquote :class="{ 'is-expanded': !shouldCollapseEvidence(evidence) || isEvidenceExpanded(evidence) }">“{{ evidence.quote }}”</blockquote>
                  <div class="citation-footer">
                    <el-button v-if="shouldCollapseEvidence(evidence)" link class="expand-evidence" @click="toggleEvidence(evidence)">
                      {{ isEvidenceExpanded(evidence) ? '收起证据' : '展开证据' }}
                    </el-button>
                    <span
                      v-if="evidenceActionMessage(evidence)"
                      class="citation-action-note"
                    >
                      {{ evidenceActionMessage(evidence) }}
                    </span>
                  </div>
                </article>
              </div>
              <p v-else class="empty-evidence">暂无可绑定的合同原文证据</p>
            </section>
            <section class="report-text-block suggestion-block">
              <h4>修改建议</h4>
              <p>{{ issue.suggestion }}</p>
            </section>
          </div>
        </el-card>
      </div>
    </section>

    <el-card v-if="report.sources.length" shadow="never" class="content-card report-section sources-section">
      <button class="sources-toggle" type="button" @click="sourcesExpanded = !sourcesExpanded">
        <span>
          <strong>报告引用来源</strong>
          <small>共 {{ report.sources.length }} 条已绑定来源</small>
        </span>
        <span aria-hidden="true">{{ sourcesExpanded ? '−' : '+' }}</span>
      </button>
      <div v-show="sourcesExpanded" class="source-grid">
        <div
          v-for="source in report.sources"
          :key="`${source.document_id}:${source.page ?? 'none'}:${source.chunk_index}`"
          class="source-item"
        >
          <span class="file-mark large" aria-hidden="true">来源</span>
          <div>
            <strong :title="source.filename">{{ source.filename }}</strong>
            <p>{{ formatEvidencePage(source.page) }} · Chunk #{{ source.chunk_index }}</p>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.overview-card { border-top: 3px solid var(--risk-color); }
.overview-layout { display: grid; grid-template-columns: minmax(0, 1fr) minmax(280px, .9fr); align-items: center; gap: 24px; }
.section-kicker { margin: 0; color: var(--text-secondary); font-size: 11px; font-weight: 750; letter-spacing: .08em; }
.overall-risk-title { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin: 12px 0; }
.overall-risk-title > strong { font-size: 26px; }
.overall-risk > p:last-child { margin: 0; color: var(--text-secondary); }
.overall-risk > p:last-child strong { color: var(--text-primary); font-size: 18px; }
.risk-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--risk-color); box-shadow: 0 0 0 5px color-mix(in srgb, var(--risk-color) 12%, transparent); }
.risk-distribution { display: grid; grid-template-columns: repeat(3, 1fr); border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.risk-distribution > div { display: grid; grid-template-columns: auto 1fr; align-items: center; gap: 7px; padding: 14px; }
.risk-distribution > div + div { border-left: 1px solid var(--border-color); }
.risk-distribution strong { grid-column: 2; font-size: 22px; }
.risk-distribution span:not(.distribution-dot) { color: var(--text-secondary); font-size: 12px; }
.distribution-dot { width: 7px; height: 7px; border-radius: 50%; }
.distribution-dot.high { background: #dc2626; }
.distribution-dot.medium { background: #d97706; }
.distribution-dot.low { background: #16a34a; }
.report-section { margin-top: 24px; }
.section-title, .section-heading, .issue-header { display: flex; align-items: center; }
.section-title { gap: 10px; }
.section-title > span { width: 3px; height: 20px; border-radius: 3px; background: var(--el-color-primary); }
.section-title h2, .section-heading h2 { margin: 0; font-size: 18px; }
.section-heading { justify-content: space-between; gap: 16px; margin-bottom: 14px; }
.summary-text { margin: 0; color: var(--text-regular); font-size: 15px; line-height: 2; white-space: pre-line; overflow-wrap: anywhere; }
.recommendation-list { display: grid; gap: 12px; margin: 0; padding: 0; list-style: none; }
.recommendation-list li { display: grid; grid-template-columns: 26px 1fr; align-items: start; gap: 12px; }
.recommendation-list li > span { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; color: var(--el-color-primary); background: var(--el-color-primary-light-9); font-size: 12px; font-weight: 700; }
.recommendation-list p { margin: 2px 0 0; line-height: 1.75; overflow-wrap: anywhere; }
.issue-list { display: grid; gap: 16px; }
.issue-card { border-left: 3px solid #dce5f3; }
.issue-header { justify-content: space-between; gap: 20px; }
.issue-heading-copy { min-width: 0; }
.issue-number { display: block; margin-bottom: 6px; color: var(--el-color-primary); font-size: 12px; font-weight: 700; letter-spacing: .06em; }
.issue-heading-copy h3 { margin: 0; font-size: 17px; line-height: 1.5; overflow-wrap: anywhere; }
.issue-content { display: grid; gap: 22px; }
.report-text-block h4 { margin: 0 0 8px; color: var(--text-secondary); font-size: 13px; }
.report-text-block p { margin: 0; line-height: 1.8; white-space: pre-line; overflow-wrap: anywhere; }
.evidence-list { display: grid; gap: 14px; }
.citation-item { padding: 12px 12px 12px 16px; border: 1px solid transparent; border-left: 3px solid #7da9dd; border-radius: 0 8px 8px 0; background: #fbfdff; }
.citation-item.is-active { border-color: #b9d3f2; border-left-color: var(--el-color-primary); background: #f2f7fd; box-shadow: 0 0 0 1px rgba(36, 94, 168, .04); }
.citation-topline { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.citation-heading { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-width: 0; color: var(--text-secondary); font-size: 13px; }
.citation-heading strong { color: var(--text-primary); overflow-wrap: anywhere; }
.citation-actions { display: flex; flex: 0 0 auto; align-items: center; gap: 5px; }
.citation-actions .el-button { margin-left: 0; }
.citation-location { margin: 5px 0 9px !important; color: var(--text-tertiary); font-size: 12px; }
.citation-item blockquote { display: -webkit-box; margin: 0; overflow: hidden; color: #334155; font-size: 14px; line-height: 1.85; white-space: pre-line; overflow-wrap: anywhere; -webkit-box-orient: vertical; -webkit-line-clamp: 3; }
.citation-item blockquote.is-expanded { display: block; overflow: visible; }
.citation-footer { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 6px; }
.expand-evidence { padding: 0; font-size: 12px; }
.citation-action-note { color: var(--text-tertiary); font-size: 12px; }
.sources-section :deep(.el-card__body) { padding: 0; }
.empty-evidence { color: var(--text-tertiary); font-size: 13px; }
.suggestion-block { padding: 16px; border: 1px solid #d9e8fb; border-radius: var(--radius-sm); background: #f3f8ff; }
.suggestion-block h4 { color: #2563a8; }
.source-grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
.source-item { display: flex; align-items: center; gap: 12px; min-width: 0; padding: 14px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); }
.source-item > div { min-width: 0; }
.source-item strong { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.source-item p { margin: 5px 0 0; color: var(--text-secondary); font-size: 13px; }
.sources-toggle { display: flex; width: 100%; align-items: center; justify-content: space-between; gap: 16px; padding: 18px 20px; border: 0; color: var(--text-primary); background: transparent; cursor: pointer; text-align: left; }
.sources-toggle > span:first-child { display: grid; gap: 3px; }
.sources-toggle small { color: var(--text-tertiary); font-weight: 400; }
.source-grid { padding: 0 20px 18px; }

@media (max-width: 767px) {
  .risk-distribution { grid-template-columns: 1fr; }
  .risk-distribution > div { grid-template-columns: auto 1fr auto; padding: 12px 14px; }
  .overview-layout { grid-template-columns: 1fr; }
  .risk-distribution > div + div { border-top: 1px solid var(--border-color); border-left: 0; }
  .risk-distribution strong { grid-column: 3; }
  .issue-header { align-items: flex-start; }
  .citation-topline { display: grid; }
  .citation-actions { justify-content: space-between; }
  .citation-item { padding: 12px; }
}
</style>
