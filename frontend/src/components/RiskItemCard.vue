<script setup lang="ts">
import EvidenceCitationPanel from '@/components/EvidenceCitationPanel.vue'
import { riskLevelLabels, riskCategoryLabel } from '@/utils/riskPresentation'
import type { ContractEvidence, LegalReportSource, LegalRiskIssue } from '@/types/api'
defineProps<{
  issue: LegalRiskIssue; index: number; legalSources: LegalReportSource[]
  selectedEvidenceKey: string | null; evidenceActionMessage: (evidence: ContractEvidence) => string
  canFollowUp?: boolean; canOpenOriginal?: boolean
}>()
const emit = defineEmits<{
  viewSource: [evidence: ContractEvidence]
  followUp: [index: number]; openOriginal: []
}>()
</script>
<template>
  <details class="risk-item" :data-finding-index="index" :open="index === 0">
    <summary tabindex="0"><span class="risk-number">风险 {{ String(index + 1).padStart(2, '0') }}</span><strong>{{ issue.clause }}</strong><span :class="['severity', issue.severity]">{{ riskLevelLabels[issue.severity] }}</span><span class="detail-hint">展开 / 收起详情</span></summary>
    <div class="risk-body">
      <dl class="finding-metadata">
        <div><dt>严重程度</dt><dd>{{ riskLevelLabels[issue.severity] }}</dd></div>
        <div><dt>报告分类</dt><dd>{{ riskCategoryLabel(issue.risk_category) }}</dd></div>
        <div class="clause-field"><dt>关联条款</dt><dd>{{ issue.clause }}</dd></div>
      </dl>
      <section><h4>为何标记此风险？</h4><p>{{ issue.risk }}</p><small>以上为现有报告说明，不是新增法律判断或模型内部推理。</small></section>
      <EvidenceCitationPanel :issue="issue" :legal-sources="legalSources" :selected-evidence-key="selectedEvidenceKey" :evidence-action-message="evidenceActionMessage" @view-source="emit('viewSource', $event)" />
      <section class="suggestion"><span class="action-eyebrow">下一步行动</span><h4>建议行动 · {{ issue.clause }}</h4><p>{{ issue.suggestion || '当前报告未提供修改建议，请结合原文进一步核对。' }}</p><small>来自已有审查报告，可作为人工复核与谈判的起点。</small></section>
      <div v-if="!issue.evidence.some(evidence => !evidenceActionMessage(evidence))" class="source-fallback"><el-button :disabled="!canOpenOriginal" @click="emit('openOriginal')">查看合同原文</el-button><small>未提供具体定位；打开原合同后请人工查找，不推测页码。</small></div>
      <footer v-if="canFollowUp" class="finding-actions">
        <el-button type="primary" plain @click="emit('followUp', index)">继续询问</el-button>
        <small>围绕这项风险继续讨论，形成具体修改方案。</small>
      </footer>
    </div>
  </details>
</template>
<style scoped>
.risk-item { scroll-margin-top: 24px; border: 1px solid #dde5ec; border-left: 3px solid #7094ad; border-radius: 10px; background: #fff; overflow: hidden; }
summary { padding: 18px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center; cursor: pointer; list-style: none; }summary::-webkit-details-marker { display: none; }summary:focus-visible { outline: 2px solid #37748f; outline-offset: -2px; }summary > strong { flex: 1; min-width: 140px; overflow-wrap: anywhere; line-height: 1.6; }
.risk-number, .detail-hint { font-size: 11px; color: #6c8295; }.detail-hint { width: 100%; }.severity { padding: 4px 8px; font-size: 12px; background: #eef2f6; border-radius: 6px; white-space: nowrap; }.high, .critical { color: #a93535; background: #fff0ee; }.medium { color: #936318; background: #fff7e9; }.low { color: #277553; background: #edf8f1; }
.risk-body { padding: 0 20px 20px; display: grid; gap: 22px; min-width: 0; }h4 { margin: 0 0 8px; font-size: 13px; color: #557087; }p { margin: 0; font-size: 14px; line-height: 1.9; white-space: pre-line; overflow-wrap: anywhere; }small { color: #637b8e; font-size: 11px; line-height: 1.8; }
.finding-metadata { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; border-top: 1px solid #e4ebf1; padding-top: 18px; margin: 0; }.finding-metadata dt { font-size: 11px; color: #637b8e; }.finding-metadata dd { margin: 6px 0 0; font-size: 13px; overflow-wrap: anywhere; }.clause-field { grid-column: 1 / -1; }
.suggestion { background: #edf5fa; padding: 16px; border-radius: 8px; }.finding-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
.suggestion { border: 1px solid #e4e1f6; border-radius: 16px; background: linear-gradient(110deg,#f4f1ff,#f3f8ff); }
.suggestion h4 { margin: 8px 0; color: #514a85; font-size: 16px; }.suggestion p { font-size: 16px; }.suggestion small { display: block; margin-top: 12px; font-size: 12px; }
.action-eyebrow { font-size: 12px; color: #7a6cb0; }.source-fallback { display: grid; justify-items: start; gap: 8px; }.risk-item { border-radius: 18px; border-left-color: #8075cb; }.finding-actions small { font-size: 12px; }
</style>
