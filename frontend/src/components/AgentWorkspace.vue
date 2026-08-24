<script setup lang="ts">
import axios from 'axios'
import { ref } from 'vue'

import { askDocumentAgent } from '@/api/agent'
import type { ContractEvidence, LegalRiskReport, ReportSource } from '@/types/api'
import LegalRiskReportPanel from '@/components/LegalRiskReportPanel.vue'

const props = defineProps<{
  databaseDocumentId: number
  selectedEvidenceKey: string | null
  evidenceActionMessage: (evidence: ContractEvidence) => string
}>()

const emit = defineEmits<{
  viewSource: [evidence: ContractEvidence]
}>()

const question = ref('')
const submitting = ref(false)
const error = ref('')
const latestReport = ref<LegalRiskReport | null>(null)
const quickQuestions = [
  '分析付款期限与付款条件',
  '检查自动续期和终止机制',
  '识别违约责任与责任上限风险',
]

function reportSourceKey(source: ReportSource): string {
  if (source.type === 'legal') {
    return 'legal:' + (source.article_id ?? source.law_name) + ':' + source.article_number
  }
  return 'contract:' + source.document_id + ':' + (source.page ?? 'none') + ':' + source.chunk_index
}

function mergeReportSources(sources: ReportSource[]): ReportSource[] {
  return [...new Map(sources.map((source) => [reportSourceKey(source), source])).values()]
}

function fillQuestion(value: string) {
  question.value = value
}

function safeErrorMessage(cause: unknown): string {
  if (!axios.isAxiosError(cause)) return '请求失败，请稍后重试。'
  if (cause.response?.status === 401) return '登录状态已失效，请重新登录。'
  if (cause.code === 'ECONNABORTED' || cause.code === 'ETIMEDOUT') {
    return '分析时间较长，请稍后重试。'
  }
  if (cause.response?.status === 502) return 'Agent 服务暂时不可用，请稍后重试。'
  if (cause.response?.status === 404) return '当前合同不可用或无权访问。'
  return '请求失败，请稍后重试。'
}

async function submit() {
  const normalizedQuestion = question.value.trim()
  if (!normalizedQuestion) {
    error.value = '请输入需要分析的问题。'
    return
  }
  if (normalizedQuestion.length > 8000) {
    error.value = '问题不能超过 8000 个字符。'
    return
  }

  submitting.value = true
  error.value = ''
  latestReport.value = null
  try {
    const response = await askDocumentAgent(
      props.databaseDocumentId,
      normalizedQuestion,
    )
    latestReport.value = {
      ...response.analysis,
      sources: mergeReportSources([...response.analysis.sources, ...response.sources]),
    }
  } catch (cause: unknown) {
    error.value = safeErrorMessage(cause)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="agent-workspace" aria-label="合同 Agent">
    <el-card shadow="never" class="content-card agent-composer-card">
      <div class="agent-heading">
        <div>
          <p class="section-kicker">合同智能助手</p>
          <h2>合同 Agent</h2>
          <p>针对当前合同进行单次、证据驱动的法律风险分析。</p>
        </div>
        <el-tag type="info" effect="plain">单次分析</el-tag>
      </div>

      <div class="quick-questions" aria-label="常用问题">
        <span>快速提问</span>
        <el-button
          v-for="item in quickQuestions"
          :key="item"
          plain
          :disabled="submitting"
          @click="fillQuestion(item)"
        >{{ item }}</el-button>
      </div>

      <el-input
        v-model="question"
        type="textarea"
        :rows="4"
        maxlength="8000"
        show-word-limit
        resize="vertical"
        :disabled="submitting"
        placeholder="例如：请分析付款期限、自动续期和责任上限风险"
        @keydown.ctrl.enter.prevent="submit"
        @keydown.meta.enter.prevent="submit"
      />

      <div class="composer-footer">
        <span>Ctrl / ⌘ + Enter 发送 · 每次提问独立处理</span>
        <el-button
          type="primary"
          :loading="submitting"
          :disabled="submitting || !question.trim()"
          @click="submit"
        >
          发送
        </el-button>
      </div>
    </el-card>

    <el-alert
      v-if="error"
      class="agent-state-alert"
      :title="error"
      type="error"
      :closable="true"
      show-icon
      @close="error = ''"
    />

    <el-card
      v-if="submitting"
      shadow="never"
      class="content-card agent-loading-card"
      aria-live="polite"
    >
      <span class="agent-loading-mark" aria-hidden="true">AI</span>
      <div class="agent-loading-copy">
        <h3>Agent 正在分析当前合同…</h3>
        <p>系统正在检索合同证据并验证风险结论，请勿重复提交。</p>
        <div class="agent-loading-steps" aria-label="分析流程">
          <span class="is-active">检索证据</span>
          <span>分析风险</span>
          <span>验证引用</span>
        </div>
      </div>
    </el-card>

    <section v-if="latestReport" class="agent-answer-section" aria-label="Agent 分析结论">
      <div class="agent-answer-heading">
        <div>
          <p class="section-kicker">分析结论</p>
          <h2>基于当前合同的审查结果</h2>
        </div>
        <span>已绑定合同证据与建议</span>
      </div>
      <LegalRiskReportPanel
        :report="latestReport"
        :selected-evidence-key="selectedEvidenceKey"
        :evidence-action-message="evidenceActionMessage"
        @view-source="emit('viewSource', $event)"
      />
    </section>

    <el-empty
      v-else-if="!submitting && !error"
      description="输入一个关于当前合同的问题开始分析"
      :image-size="76"
    />
  </section>
</template>

<style scoped>
.agent-workspace { min-width: 0; }
.agent-composer-card { margin-bottom: 18px; }
.agent-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; margin-bottom: 18px; }
.agent-heading h2 { margin: 4px 0 7px; font-size: 20px; }
.agent-heading p { margin: 0; color: var(--text-secondary); line-height: 1.7; }
.section-kicker { color: var(--el-color-primary) !important; font-size: 11px; font-weight: 750; letter-spacing: .08em; }
.composer-footer { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin-top: 14px; }
.composer-footer span { color: var(--text-tertiary); font-size: 12px; line-height: 1.6; }
.agent-state-alert { margin: 16px 0; }
.agent-answer-section { margin-top: 22px; }
.agent-answer-heading { display: flex; align-items: end; justify-content: space-between; gap: 16px; margin: 0 0 14px; }
.agent-answer-heading h2 { margin: 4px 0 0; font-size: 18px; }
.agent-answer-heading > span { color: var(--text-tertiary); font-size: 12px; }

.agent-loading-card :deep(.el-card__body) { display: flex; align-items: center; gap: 15px; }
.agent-loading-card h3 { margin: 0 0 5px; font-size: 16px; }
.agent-loading-card p { margin: 0; color: var(--text-secondary); font-size: 13px; }
.agent-loading-mark { display: grid; flex: 0 0 auto; place-items: center; width: 42px; height: 42px; border-radius: 11px; color: #fff; background: var(--el-color-primary); font-size: 12px; font-weight: 800; }

.quick-questions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 14px; }
.quick-questions > span { margin-right: 2px; color: var(--text-tertiary); font-size: 12px; }
.quick-questions .el-button { margin-left: 0; border-color: #dbe5f1; color: #42607e; background: #f8fafc; }
.agent-loading-copy { flex: 1; min-width: 0; }
.agent-loading-steps { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 12px; }
.agent-loading-steps span { padding: 4px 8px; border-radius: 999px; color: var(--text-tertiary); background: #f1f5f9; font-size: 11px; }
.agent-loading-steps span.is-active { color: #245ea8; background: #eaf2fc; }

@media (max-width: 600px) {
  .agent-heading, .composer-footer, .agent-answer-heading { align-items: stretch; flex-direction: column; }
  .composer-footer .el-button { width: 100%; }
}
</style>
