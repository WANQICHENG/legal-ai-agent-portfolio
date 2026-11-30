<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import ReportHighlights from '@/components/ReportHighlights.vue'
import RiskSummaryCard from '@/components/RiskSummaryCard.vue'
import RiskItemCard from '@/components/RiskItemCard.vue'
import type { ContractEvidence, ContractReportSource, LegalReportSource, LegalRiskLevel, LegalRiskReport } from '@/types/api'
const props = defineProps<{
  report: LegalRiskReport
  canFollowUp?: boolean
  canOpenOriginal?: boolean
  selectedEvidenceKey: string | null
  evidenceActionMessage: (evidence: ContractEvidence) => string
}>()
const emit = defineEmits<{ viewSource: [evidence: ContractEvidence]; followUp: [index: number]; openOriginal: [] }>()
const reportElement = ref<HTMLElement>()
async function openReportIssue(index: number) {
  severityFilter.value = 'all'; categoryFilter.value = undefined
  await nextTick()
  const finding = reportElement.value?.querySelector<HTMLDetailsElement>(`[data-finding-index="${index}"]`)
  if (!finding) return
  finding.open = true
  finding.scrollIntoView({ block: 'start' })
  finding.querySelector<HTMLElement>('summary')?.focus({ preventScroll: true })
}
const sourcesExpanded = ref(false)
const severityFilter = ref<LegalRiskLevel | 'all'>('all')
const categoryFilter = ref<string | null | undefined>(undefined)
const filteredIssues = computed(() => props.report.issues.map((issue, index) => ({ issue, index }))
  .filter(item => (severityFilter.value === 'all' || item.issue.severity === severityFilter.value)
    && (categoryFilter.value === undefined || (item.issue.risk_category || null) === categoryFilter.value)))
watch(() => props.report, () => { severityFilter.value = 'all'; categoryFilter.value = undefined; sourcesExpanded.value = false })
const contractSources = computed(() => props.report.sources.filter((source): source is ContractReportSource => source.type !== 'legal'))
const legalSources = computed(() => props.report.sources.filter((source): source is LegalReportSource => source.type === 'legal'))
function formatEvidencePage(page: number | null): string {
  return page === null ? '页码不可用' : page < 1 ? '页码无效' : `第 ${page} 页`
}
function contractSourceKey(source: ContractReportSource): string {
  return source.document_id + ':' + (source.page ?? 'none') + ':' + source.chunk_index
}
function legalSourceKey(source: LegalReportSource): string {
  return source.citation_id ?? source.article_id ?? source.law_name + ':' + source.article_number
}
</script>

<template>
  <div ref="reportElement" class="legal-risk-report-panel">
    <RiskSummaryCard :issues="report.issues" :overall-risk="report.risk_level" :selected="severityFilter" :selected-category="categoryFilter" @select="severityFilter = $event" @select-category="categoryFilter = $event" />
    <ReportHighlights :issues="report.issues" @open="openReportIssue" />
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
        description="报告暂未列出风险事项，请结合合同原文复核"
      />
      <el-empty v-else-if="!filteredIssues.length" description="当前筛选没有风险事项">
        <el-button @click="severityFilter = 'all'; categoryFilter = undefined">查看全部风险</el-button>
      </el-empty>
      <div v-else class="issue-list">
        <RiskItemCard v-for="entry in filteredIssues" :key="entry.index"
          :issue="entry.issue" :index="entry.index" :legal-sources="legalSources" :can-follow-up="canFollowUp" :can-open-original="canOpenOriginal"
          :selected-evidence-key="selectedEvidenceKey" :evidence-action-message="evidenceActionMessage"
          @view-source="emit('viewSource', $event)" @follow-up="emit('followUp', $event)" @open-original="emit('openOriginal')" />
      </div>
    </section>

    <el-card shadow="never" class="content-card report-section sources-section citation-viewer">
      <button class="sources-toggle" type="button" @click="sourcesExpanded = !sourcesExpanded">
        <span>
          <strong>引用依据</strong>
          <small>合同依据 {{ contractSources.length }} 条 · 法律依据 {{ legalSources.length }} 条</small>
        </span>
        <span aria-hidden="true">{{ sourcesExpanded ? '−' : '+' }}</span>
      </button>
      <div v-show="sourcesExpanded" class="citation-viewer-content">
        <section class="citation-source-group">
          <div class="citation-source-heading">
            <h3>合同来源</h3>
            <span>合同依据</span>
          </div>
          <div v-if="contractSources.length" class="source-grid">
            <div
              v-for="source in contractSources"
              :key="contractSourceKey(source)"
              class="source-item"
            >
              <span class="file-mark large" aria-hidden="true">合同</span>
              <div>
                <strong :title="source.filename">{{ source.filename }}</strong>
                <p>{{ formatEvidencePage(source.page) }} · 片段 #{{ source.chunk_index }}</p>
              </div>
            </div>
          </div>
          <p v-else class="empty-source">暂无可展示的合同依据</p>
        </section>

        <section class="citation-source-group legal-source-group">
          <div class="citation-source-heading">
            <h3>法律依据</h3>
            <span>法律来源</span>
          </div>
          <div v-if="legalSources.length" class="legal-source-list">
            <article
              v-for="source in legalSources"
              :key="legalSourceKey(source)"
              class="legal-source-item"
            >
              <div>
                <strong>{{ source.law_name }}</strong>
                <p>{{ source.article_number }} · {{ source.status }}</p>
              </div>
              <p class="legal-source-origin">来源：{{ source.source }}</p>
            </article>
          </div>
          <p v-else class="empty-source">当前分析主要基于合同文本证据<br>未返回外部法律引用</p>
        </section>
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

.demo-risk-summary-card { border-top: 3px solid var(--risk-color); }
.risk-summary-heading { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.risk-summary-heading h2 { margin: 5px 0 0; font-size: 20px; }
.risk-summary-caption { margin: 14px 0 -4px; color: var(--text-secondary); font-size: 13px; }
.risk-summary-caption strong { color: var(--text-primary); font-size: 16px; }
.risk-stat-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); margin-top: 20px; overflow: hidden; border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.risk-stat-grid > div { display: grid; gap: 5px; padding: 14px 16px; }
.risk-stat-grid > div + div { border-left: 1px solid var(--border-color); }
.risk-stat-grid span { color: var(--text-secondary); font-size: 12px; }
.risk-stat-grid strong { color: var(--text-primary); font-size: 24px; line-height: 1.1; }
.citation-viewer-content { display: grid; gap: 22px; padding: 0 20px 20px; }
.citation-source-group { display: grid; gap: 12px; }
.citation-source-heading { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
.citation-source-heading h3 { margin: 0; font-size: 14px; }
.citation-source-heading span, .empty-source { margin: 0; color: var(--text-tertiary); font-size: 12px; }
.legal-source-group { padding-top: 20px; border-top: 1px solid var(--border-color); }
.legal-source-list { display: grid; gap: 10px; }
.legal-source-item { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: start; gap: 12px; padding: 14px; border: 1px solid #dbe7f5; border-left: 3px solid #7da9dd; border-radius: 0 var(--radius-sm) var(--radius-sm) 0; background: #fbfdff; }
.legal-source-item strong { display: block; color: var(--text-primary); overflow-wrap: anywhere; }
.legal-source-item p { margin: 5px 0 0; color: var(--text-secondary); font-size: 12px; line-height: 1.6; }
.legal-source-item .legal-source-origin { text-align: right; overflow-wrap: anywhere; }

@media (max-width: 767px) {
  .risk-summary-heading { align-items: flex-start; flex-direction: column; }
  .risk-stat-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .risk-stat-grid > div:nth-child(3) { border-left: 0; border-top: 1px solid var(--border-color); }
  .risk-stat-grid > div:nth-child(4) { border-top: 1px solid var(--border-color); }
  .legal-source-item { grid-template-columns: 1fr; }
  .legal-source-item .legal-source-origin { text-align: left; }
  .issue-header { align-items: flex-start; }
  .citation-topline { display: grid; }
  .citation-actions { justify-content: space-between; }
  .citation-item { padding: 12px; }
}
</style>
