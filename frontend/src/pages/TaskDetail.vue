<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'

import { getReviewOptions, listDocuments } from '@/api/documents'
import { getTask } from '@/api/tasks'
import AgentWorkspace from '@/components/AgentWorkspace.vue'
import AppShell from '@/components/AppShell.vue'
import LegalRiskReportPanel from '@/components/LegalRiskReportPanel.vue'
import PdfPreview from '@/components/PdfPreview.vue'
import type {
  AnalysisTask,
  ContractEvidence,
  DocumentItem,
  ReportSource,
  ReviewConfigurationMetadata,
  ReviewOptions,
  LegalRiskIssue,
  LegalRiskLevel,
  LegalRiskReport,
  TaskStatus,
} from '@/types/api'

type TagType = 'danger' | 'warning' | 'success' | 'info'

interface StatusPresentation {
  label: string
  type: TagType
}

type TimelineState = 'complete' | 'active' | 'pending'

interface TimelineStage {
  label: string
  state: TimelineState
}

const props = defineProps<{ id: string }>()
const route = useRoute()
const task = ref<AnalysisTask>()
const reviewOptions = ref<ReviewOptions>()
const loading = ref(false)
const currentDocument = ref<DocumentItem>()
const documentContextLoading = ref(false)
const documentContextError = ref('')
const selectedPage = ref<number | null>(null)
const selectedEvidencePage = ref<number | null>(null)
const selectedEvidenceKey = ref<string | null>(null)
const selectedEvidenceQuote = ref<string | null>(null)
const previewTotalPages = ref(0)
const citationNotice = ref('')
const activeWorkspaceTab = ref<'report' | 'agent'>('report')
let timer: number | undefined

const reviewStages = ['合同上传完成', '文档解析', '条款识别', '风险分析', '证据绑定', '报告生成']

const statusPresentations: Record<TaskStatus, StatusPresentation> = {
  PENDING: { label: '合同上传完成', type: 'info' },
  PROCESSING: { label: '正在处理合同', type: 'warning' },
  SUCCESS: { label: '分析完成', type: 'success' },
  FAILED: { label: '分析未完成', type: 'danger' },
}

const statusPresentation = computed<StatusPresentation>(() => (
  task.value ? statusPresentations[task.value.status] : { label: '加载中', type: 'info' }
))
const report = computed<LegalRiskReport | null>(() => parseReport(task.value?.result))
const reviewConfiguration = computed<ReviewConfigurationMetadata | null>(
  () => parseReviewConfiguration(task.value?.result),
)
const reviewPresentation = computed(() => {
  const configuration = reviewConfiguration.value
  const options = reviewOptions.value
  if (!configuration || !options) return null
  const skill = options.skills.find((item) => item.id === configuration.skill_id)
  const mode = options.review_modes.find((item) => item.id === configuration.review_mode)
  if (!skill || !mode) return null
  const labels = new Map(
    skill.review_dimensions.map((item) => [item.id, item.label]),
  )
  return {
    skillLabel: skill.label,
    modeLabel: mode.label,
    focusLabels: configuration.focus_dimensions
      .map((item) => labels.get(item))
      .filter((item): item is string => Boolean(item)),
  }
})
const analysisTimeline = computed<TimelineStage[]>(() => {
  const status = task.value?.status
  const completeCount = status === 'SUCCESS' ? reviewStages.length : 1
  const activeIndex = status === 'PROCESSING' ? completeCount : -1
  return reviewStages.map((label, index) => ({
    label,
    state: index < completeCount ? 'complete' : index === activeIndex ? 'active' : 'pending',
  }))
})
const progressPercentage = computed(() => {
  const value = Number.parseInt(task.value?.progress ?? '0', 10)
  return Number.isNaN(value) ? 0 : Math.min(100, Math.max(0, value))
})
const isPdfDocument = computed(() => currentDocument.value?.filename.toLowerCase().endsWith('.pdf') ?? false)

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function parseReviewConfiguration(
  rawResult: string | null | undefined,
): ReviewConfigurationMetadata | null {
  if (!rawResult) return null
  try {
    const parsed: unknown = JSON.parse(rawResult)
    if (!isRecord(parsed) || !isRecord(parsed.review_configuration)) return null
    const configuration = parsed.review_configuration
    const skillId = readString(configuration, 'skill_id')
    const reviewMode = readString(configuration, 'review_mode')
    const focusDimensions = Array.isArray(configuration.focus_dimensions)
      ? configuration.focus_dimensions.filter((value): value is string => typeof value === 'string')
      : []
    const customTopicCount = readNonNegativeInteger(configuration, 'custom_topic_count')
    if (!skillId || !reviewMode || customTopicCount === null) {
      return null
    }
    return {
      skill_id: skillId as ReviewConfigurationMetadata['skill_id'],
      review_mode: reviewMode as ReviewConfigurationMetadata['review_mode'],
      focus_dimensions: focusDimensions,
      custom_topic_count: customTopicCount,
    }
  } catch {
    return null
  }
}

function readString(record: Record<string, unknown>, key: string, fallback = ''): string {
  const value = record[key]
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function readNonNegativeInteger(record: Record<string, unknown>, key: string): number | null {
  const value = record[key]
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 ? value : null
}

function readEvidencePage(record: Record<string, unknown>): number | null | undefined {
  if (!Object.prototype.hasOwnProperty.call(record, 'page')) return undefined
  const value = record.page
  if (value === null) return null
  return typeof value === 'number' && Number.isInteger(value) ? value : undefined
}

function normalizeRiskLevel(value: unknown): LegalRiskLevel {
  if (typeof value !== 'string') return 'unknown'
  const level = value.toLowerCase()
  return level === 'critical' || level === 'high' || level === 'medium' || level === 'low'
    ? level
    : 'unknown'
}

function parseEvidence(value: unknown): ContractEvidence[] {
  if (!Array.isArray(value)) return []
  return value
    .filter(isRecord)
    .map((item): ContractEvidence | null => {
      const documentId = readString(item, 'document_id')
      const filename = readString(item, 'filename')
      const page = readEvidencePage(item)
      const chunkIndex = readNonNegativeInteger(item, 'chunk_index')
      const quote = readString(item, 'quote')
      if (!documentId || !filename || page === undefined || chunkIndex === null || !quote) return null
      return {
        document_id: documentId,
        filename,
        page,
        chunk_index: chunkIndex,
        quote,
      }
    })
    .filter((item): item is ContractEvidence => item !== null)
}

function parseIssues(value: unknown): LegalRiskIssue[] {
  if (!Array.isArray(value)) return []
  return value.filter(isRecord).map((issue) => ({
    clause: readString(issue, 'clause', '未标明具体条款'),
    risk: readString(issue, 'risk', '暂无风险说明'),
    severity: normalizeRiskLevel(issue.severity),
    evidence: parseEvidence(issue.evidence),
    suggestion: readString(issue, 'suggestion', '建议由专业律师进一步复核'),
  }))
}

function parseRecommendations(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === 'string' && Boolean(item.trim()))
    : []
}

function parseSources(value: unknown): ReportSource[] {
  if (!Array.isArray(value)) return []
  const sources = value
    .filter(isRecord)
    .map((source): ReportSource | null => {
      if (source.type === 'legal') {
        const lawName = readString(source, 'law_name')
        const articleNumber = readString(source, 'article_number')
        const status = readString(source, 'status')
        const legalSource = readString(source, 'source')
        if (
          !lawName
          || !articleNumber
          || !legalSource
          || (status !== 'active' && status !== 'repealed' && status !== 'unknown')
        ) return null
        return {
          type: 'legal',
          citation_id: readString(source, 'citation_id') || undefined,
          evidence_id: readString(source, 'evidence_id') || undefined,
          article_id: readString(source, 'article_id') || undefined,
          law_name: lawName,
          article_number: articleNumber,
          status,
          effective_date: readString(source, 'effective_date') || undefined,
          source: legalSource,
        }
      }
      const documentId = readString(source, 'document_id')
      const filename = readString(source, 'filename')
      const page = readEvidencePage(source)
      const chunkIndex = readNonNegativeInteger(source, 'chunk_index')
      if (!documentId || !filename || page === undefined || chunkIndex === null) return null
      return {
        type: 'contract',
        document_id: documentId,
        filename,
        page,
        chunk_index: chunkIndex,
      }
    })
    .filter((source): source is ReportSource => source !== null)

  return [...new Map(
    sources.map((source) => {
      const key = source.type === 'legal'
        ? 'legal:' + (source.article_id ?? source.law_name) + ':' + source.article_number
        : 'contract:' + source.document_id + ':' + (source.page ?? 'none') + ':' + source.chunk_index
      return [key, source]
    }),
  ).values()]
}

function parseReport(rawResult: string | null | undefined): LegalRiskReport | null {
  if (!rawResult) return null
  try {
    const parsed: unknown = JSON.parse(rawResult)
    if (!isRecord(parsed)) return null
    const root = isRecord(parsed.analysis) ? parsed.analysis : parsed
    return {
      summary: readString(root, 'summary', '暂无合同摘要'),
      risk_level: normalizeRiskLevel(root.risk_level),
      issues: parseIssues(root.issues),
      recommendations: parseRecommendations(root.recommendations),
      sources: parseSources([
        ...(Array.isArray(root.sources) ? root.sources : []),
        ...(root !== parsed && Array.isArray(parsed.sources) ? parsed.sources : []),
      ]),
    }
  } catch {
    return null
  }
}

function normalizeDocumentId(value: number | string): string {
  return String(value).trim()
}

function evidenceKey(evidence: ContractEvidence): string {
  return `${normalizeDocumentId(evidence.document_id)}:${evidence.page ?? 'none'}:${evidence.chunk_index}:${evidence.quote}`
}

function isEvidenceForCurrentDocument(evidence: ContractEvidence): boolean {
  const vectorDocumentId = currentDocument.value?.documentId
  if (!vectorDocumentId) return false
  return normalizeDocumentId(evidence.document_id) === normalizeDocumentId(vectorDocumentId)
}

function evidenceActionMessage(evidence: ContractEvidence): string {
  if (evidence.page === null) return '页码不可用'
  if (!currentDocument.value) return documentContextLoading.value ? '正在确认当前合同' : '当前合同原文件不可用'
  if (!isEvidenceForCurrentDocument(evidence)) return '引用文档与当前合同不匹配'
  if (!isPdfDocument.value) return '当前文件不支持 PDF 在线预览'
  if (evidence.page < 1 || (previewTotalPages.value > 0 && evidence.page > previewTotalPages.value)) {
    return '引用页码超出文档范围'
  }
  return ''
}

function canViewEvidence(evidence: ContractEvidence): boolean {
  return evidenceActionMessage(evidence) === ''
}

function viewEvidence(evidence: ContractEvidence) {
  if (!canViewEvidence(evidence) || evidence.page === null) return
  selectedEvidenceKey.value = evidenceKey(evidence)
  selectedEvidencePage.value = evidence.page
  selectedPage.value = evidence.page
  selectedEvidenceQuote.value = evidence.quote
  citationNotice.value = ''
}

function handlePreviewPageChange(page: number) {
  selectedPage.value = page
  if (selectedEvidencePage.value !== null && selectedEvidencePage.value !== page) {
    selectedEvidenceKey.value = null
    selectedEvidencePage.value = null
    selectedEvidenceQuote.value = null
  }
}

function handlePageCountChange(pageCount: number) {
  previewTotalPages.value = pageCount
  if (
    selectedEvidencePage.value !== null
    && pageCount > 0
    && (selectedEvidencePage.value < 1 || selectedEvidencePage.value > pageCount)
  ) {
    handleInvalidTargetPage('引用页码超出文档范围')
  }
}

function handleInvalidTargetPage(message: string) {
  selectedEvidenceKey.value = null
  selectedEvidencePage.value = null
  selectedPage.value = null
  selectedEvidenceQuote.value = null
  citationNotice.value = message
}

function getRouteDocumentId(): number | null {
  const value = Array.isArray(route.query.documentId) ? route.query.documentId[0] : route.query.documentId
  if (typeof value !== 'string') return null
  const documentId = Number(value)
  return Number.isInteger(documentId) && documentId > 0 ? documentId : null
}

async function loadDocumentContext() {
  documentContextLoading.value = true
  documentContextError.value = ''
  try {
    const documents = await listDocuments()
    const taskId = Number(props.id)
    const routeDocumentId = getRouteDocumentId()
    const routeDocument = routeDocumentId === null
      ? undefined
      : documents.find((document) => document.id === routeDocumentId && document.taskId === taskId)
    currentDocument.value = routeDocument ?? documents.find((document) => document.taskId === taskId)
    if (!currentDocument.value) {
      documentContextError.value = '无法确定当前任务对应的原始合同，风险报告仍可正常查看。'
    }
  } catch {
    documentContextError.value = '原始合同信息加载失败，风险报告仍可正常查看。'
  } finally {
    documentContextLoading.value = false
  }
}

async function loadReviewOptions() {
  try {
    reviewOptions.value = await getReviewOptions()
  } catch {
    reviewOptions.value = undefined
  }
}

function stopPolling() {
  if (timer !== undefined) window.clearTimeout(timer)
  timer = undefined
}

async function loadTask() {
  loading.value = true
  try {
    task.value = await getTask(props.id)
    if (task.value.status === 'PENDING' || task.value.status === 'PROCESSING') {
      timer = window.setTimeout(loadTask, 2000)
    } else {
      stopPolling()
    }
  } catch {
    stopPolling()
    ElMessage.error('任务信息加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadTask()
  void loadDocumentContext()
  void loadReviewOptions()
})
onBeforeUnmount(stopPolling)
</script>

<template>
  <AppShell>
    <div class="report-page" v-loading="loading && !task">
      <header class="report-heading">
        <el-button class="back-link" plain @click="$router.push('/dashboard')">← 返回合同工作台</el-button>
        <div class="task-context-main">
          <div class="task-context-copy">
            <div class="report-title-row">
              <span class="report-icon" aria-hidden="true">审</span>
              <div>
                <p class="report-kicker">合同审查报告</p>
                <h1>合同风险报告</h1>
              </div>
            </div>
            <p v-if="currentDocument" class="report-document-name" :title="currentDocument.filename">
              {{ currentDocument.filename }}
            </p>
            <p v-else class="report-document-name">正在加载合同信息</p>
            <div class="task-meta">
              <span>记录 #{{ id }}</span>
              <span>{{ isPdfDocument ? 'PDF' : '合同文件' }}</span>
              <span v-if="reviewPresentation">{{ reviewPresentation.skillLabel }}</span>
              <span v-if="reviewPresentation">{{ reviewPresentation.modeLabel }}</span>
              <span
                v-if="reviewPresentation?.focusLabels.length"
                :title="reviewPresentation.focusLabels.join(' / ')"
              >
                {{ reviewPresentation.focusLabels.join(' / ') }}
              </span>
              <span v-if="!reviewPresentation">合同审查</span>
            </div>
          </div>
          <el-tag v-if="task" class="task-status" :type="statusPresentation.type" effect="light" size="large">
            {{ statusPresentation.label }}
          </el-tag>
        </div>
      </header>

      <template v-if="task?.status === 'PENDING' || task?.status === 'PROCESSING'">
        <el-card shadow="never" class="content-card processing-card">
          <div class="processing-heading">
            <span class="processing-mark" aria-hidden="true">AI</span>
            <div>
              <h2>AI 正在审查合同</h2>
              <p>系统正在提取关键条款并分析潜在风险，页面将自动更新。</p>
            </div>
          </div>
          <el-progress :percentage="progressPercentage" :stroke-width="10" />
          <div class="review-stage-list" aria-label="合同分析流程">
            <div
              v-for="(stage, index) in analysisTimeline"
              :key="stage.label"
              class="review-stage"
              :class="'is-' + stage.state"
            >
              <span>{{ stage.state === 'complete' ? '✓' : index + 1 }}</span>
              <strong>{{ stage.label }}</strong>
              <small v-if="stage.state === 'active'">正在进行</small>
            </div>
          </div>
          <p class="stage-note">流程依据当前任务状态展示，不包含内部推理过程。</p>
        </el-card>
      </template>

      <template v-else-if="task?.status === 'FAILED'">
        <el-card shadow="never" class="content-card failed-card">
          <div class="failed-mark" aria-hidden="true">!</div>
          <h2>本次分析未完成</h2>
          <p>暂未生成可展示的风险报告。您可以返回合同列表，或重新上传合同后再次发起分析。</p>
          <div class="failed-actions">
            <el-button @click="$router.push('/dashboard')">返回合同列表</el-button>
            <el-button type="primary" @click="$router.push('/documents/upload')">重新上传合同</el-button>
          </div>
        </el-card>
      </template>

      <template v-else-if="task?.status === 'SUCCESS' && report">
        <section class="demo-analysis-timeline" aria-label="分析已完成流程">
          <div>
            <p class="section-kicker">分析流程</p>
            <h2>合同分析已完成</h2>
          </div>
          <ol>
            <li v-for="stage in analysisTimeline" :key="stage.label">
              <span aria-hidden="true">✓</span>
              <strong>{{ stage.label }}</strong>
            </li>
          </ol>
        </section>
        <div class="success-layout">
          <aside class="pdf-column" aria-label="原合同 PDF 预览">
            <PdfPreview
              v-if="currentDocument && isPdfDocument"
              :document-id="currentDocument.id"
              :filename="currentDocument.filename"
              :target-page="selectedPage"
              :highlight-key="selectedEvidenceKey"
              :highlight-quote="selectedEvidenceQuote"
              :highlight-page="selectedEvidencePage"
              @page-change="handlePreviewPageChange"
              @page-count-change="handlePageCountChange"
              @target-page-invalid="handleInvalidTargetPage"
            />
            <el-card v-else v-loading="documentContextLoading" shadow="never" class="pdf-unavailable-card">
              <span class="pdf-unavailable-mark" aria-hidden="true">PDF</span>
              <h2>{{ currentDocument && !isPdfDocument ? '当前文件不支持 PDF 预览' : '原始合同暂不可预览' }}</h2>
              <p>
                {{ currentDocument && !isPdfDocument
                  ? '当前合同不是 PDF 文件，仍可查看风险报告与引用证据。'
                  : (documentContextError || '正在确认当前任务对应的原始合同。') }}
              </p>
            </el-card>
          </aside>

          <main class="report-column">
            <el-alert
              v-if="citationNotice"
              class="citation-notice"
              :title="citationNotice"
              type="warning"
              :closable="true"
              show-icon
              @close="citationNotice = ''"
            />

            <el-tabs v-model="activeWorkspaceTab" class="workspace-tabs">
              <el-tab-pane label="风险报告" name="report">
                <LegalRiskReportPanel
                  :report="report"
                  :selected-evidence-key="selectedEvidenceKey"
                  :evidence-action-message="evidenceActionMessage"
                  @view-source="viewEvidence"
                />
              </el-tab-pane>
              <el-tab-pane label="Agent 问答" name="agent">
                <AgentWorkspace
                  v-if="currentDocument"
                  :database-document-id="currentDocument.id"
                  :selected-evidence-key="selectedEvidenceKey"
                  :evidence-action-message="evidenceActionMessage"
                  @view-source="viewEvidence"
                />
                <el-alert
                  v-else
                  title="当前合同不可用"
                  description="无法确定该任务对应的合同，暂时不能使用合同 Agent。"
                  type="warning"
                  :closable="false"
                  show-icon
                />
              </el-tab-pane>
            </el-tabs>
          </main>
        </div>
      </template>

      <el-alert
        v-else-if="task?.status === 'SUCCESS'"
        title="报告格式无法识别"
        description="分析已完成，但报告内容暂时无法解析，请联系系统管理员。"
        type="warning"
        :closable="false"
        show-icon
      />
    </div>
  </AppShell>
</template>

<style scoped>
.report-page { min-height: 320px; }
.report-heading { display: grid; gap: 11px; margin-bottom: 22px; }
.back-link { justify-self: start; color: var(--text-secondary); background: rgba(255, 255, 255, .75); }
.back-link:hover { color: var(--el-color-primary); border-color: #b9cde6; }
.task-context-main { display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 18px 20px; border: 1px solid var(--border-color); border-radius: var(--radius-md); background: var(--surface); box-shadow: 0 4px 14px rgba(23, 32, 51, .035); }
.task-context-copy { min-width: 0; }
.report-title-row { display: flex; align-items: center; gap: 12px; }
.report-icon { display: grid; flex: 0 0 auto; place-items: center; width: 38px; height: 38px; border-radius: 9px; color: #245ea8; background: #edf3fa; font-weight: 750; }
.report-kicker { margin: 0 0 2px; color: var(--text-secondary); font-size: 11px; font-weight: 650; }
.report-heading h1 { margin: 0; font-size: 22px; }
.report-document-name { max-width: 680px; margin: 11px 0 8px; overflow: hidden; color: var(--text-regular); font-size: 14px; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.task-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
.task-meta span { padding: 3px 8px; border: 1px solid #e1e7ef; border-radius: 999px; color: var(--text-tertiary); background: #fafbfd; font-size: 11px; }
.task-status { flex: 0 0 auto; }
.workspace-tabs :deep(.el-tabs__header) { margin-bottom: 18px; padding: 0 4px; border-bottom: 1px solid var(--border-color); }
.workspace-tabs :deep(.el-tabs__item) { height: 44px; font-weight: 650; }
.success-layout { display: grid; grid-template-columns: minmax(0, 45fr) minmax(0, 55fr); align-items: start; gap: 24px; }
.pdf-column, .report-column { min-width: 0; }
.pdf-column { position: sticky; top: 82px; }
.citation-notice { margin-bottom: 14px; }
.pdf-unavailable-card { min-height: 360px; border-color: var(--border-color); border-radius: var(--radius-md); text-align: center; }
.pdf-unavailable-card :deep(.el-card__body) { display: grid; min-height: 360px; align-content: center; justify-items: center; gap: 12px; padding: 36px; }
.pdf-unavailable-card h2 { margin: 0; font-size: 17px; }
.pdf-unavailable-card p { max-width: 360px; margin: 0; color: var(--text-secondary); font-size: 13px; line-height: 1.75; }
.pdf-unavailable-mark { display: grid; place-items: center; width: 48px; height: 48px; border: 1px solid #d8e4f2; border-radius: 12px; color: #2f6db5; background: #f0f6fd; font-size: 10px; font-weight: 800; }
.overview-card { border-top: 3px solid var(--risk-color); }
.overview-layout { display: grid; grid-template-columns: 1fr; align-items: center; gap: 24px; }
.section-kicker { margin: 0; color: var(--text-secondary); font-size: 13px; font-weight: 650; }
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
.citation-item blockquote { margin: 0; color: #334155; font-size: 14px; line-height: 1.85; white-space: pre-line; overflow-wrap: anywhere; }
.citation-action-note { margin-top: 9px !important; color: var(--text-tertiary); font-size: 12px; }
.empty-evidence { color: var(--text-tertiary); font-size: 13px; }
.suggestion-block { padding: 16px; border: 1px solid #d9e8fb; border-radius: var(--radius-sm); background: #f3f8ff; }
.suggestion-block h4 { color: #2563a8; }
.source-grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
.source-item { display: flex; align-items: center; gap: 12px; min-width: 0; padding: 14px; border: 1px solid var(--border-color); border-radius: var(--radius-sm); }
.source-item > div { min-width: 0; }
.source-item strong { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.source-item p { margin: 5px 0 0; color: var(--text-secondary); font-size: 13px; }
.processing-card, .failed-card { max-width: 780px; margin: 40px auto 0; }
.processing-heading { display: flex; align-items: center; gap: 16px; margin-bottom: 28px; }
.processing-heading h2, .failed-card h2 { margin: 0 0 6px; }
.processing-heading p, .failed-card > p { margin: 0; color: var(--text-secondary); }
.processing-mark { display: grid; flex: 0 0 auto; place-items: center; width: 48px; height: 48px; border-radius: 12px; color: #fff; background: var(--el-color-primary); font-size: 14px; font-weight: 800; }
.review-stage-list { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-top: 30px; }
.review-stage { display: flex; align-items: center; gap: 8px; color: var(--text-secondary); font-size: 13px; }
.review-stage > span { display: grid; flex: 0 0 auto; place-items: center; width: 24px; height: 24px; border: 1px solid var(--border-strong); border-radius: 50%; color: var(--text-secondary); font-size: 11px; }
.review-stage.is-complete > span { border-color: #61ae86; color: #fff; background: #2a8a62; }
.review-stage.is-active { color: #245ea8; }
.review-stage.is-active > span { border-color: #245ea8; color: #fff; background: #245ea8; }
.review-stage.is-pending { color: var(--text-tertiary); }
.review-stage small { color: var(--el-color-primary); font-size: 11px; }

.stage-note { margin: 18px 0 0; color: var(--text-tertiary); font-size: 12px; }
.failed-card { text-align: center; }
.failed-mark { display: grid; place-items: center; width: 52px; height: 52px; margin: 0 auto 18px; border-radius: 50%; color: #dc2626; background: #fef2f2; font-size: 24px; font-weight: 700; }
.error-detail { margin-top: 28px; padding: 16px; border: 1px solid #fecaca; border-radius: var(--radius-sm); text-align: left; background: #fff8f8; }
.error-detail strong { color: #991b1b; font-size: 13px; }
.error-detail p { margin: 8px 0 0; color: #7f1d1d; line-height: 1.7; overflow-wrap: anywhere; white-space: pre-line; }
.failed-actions { display: flex; justify-content: center; gap: 12px; margin-top: 24px; }

.demo-analysis-timeline { display: flex; align-items: center; justify-content: space-between; gap: 22px; margin: 0 0 20px; padding: 18px 20px; border: 1px solid #dce7f4; border-radius: var(--radius-md); background: linear-gradient(100deg, #fbfdff, #f4f8fd); }
.demo-analysis-timeline h2 { margin: 4px 0 0; font-size: 17px; }
.demo-analysis-timeline ol { display: flex; flex: 1; justify-content: flex-end; gap: 16px; margin: 0; padding: 0; list-style: none; }
.demo-analysis-timeline li { display: flex; align-items: center; gap: 7px; color: #3f5873; font-size: 12px; white-space: nowrap; }
.demo-analysis-timeline li span { display: grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; color: #fff; background: #2a8a62; font-size: 11px; font-weight: 800; }

@media (max-width: 1020px) {
  .success-layout { grid-template-columns: 1fr; }
  .pdf-column { position: static; }
}

@media (max-width: 767px) {
  .task-context-main { align-items: flex-start; flex-direction: column; padding: 16px; }
  .demo-analysis-timeline { align-items: flex-start; flex-direction: column; }
  .demo-analysis-timeline ol { flex-wrap: wrap; justify-content: flex-start; gap: 10px 14px; }
  .task-status { align-self: flex-start; }
  .risk-distribution { grid-template-columns: 1fr; }
  .risk-distribution > div { grid-template-columns: auto 1fr auto; padding: 12px 14px; }
  .risk-distribution > div + div { border-top: 1px solid var(--border-color); border-left: 0; }
  .risk-distribution strong { grid-column: 3; }
  .issue-header { align-items: flex-start; }
  .review-stage-list { grid-template-columns: 1fr; }
  .citation-topline { display: grid; }
  .citation-actions { justify-content: space-between; }
  .citation-item { padding: 12px; }
  .failed-actions { flex-direction: column-reverse; }
  .failed-actions .el-button { margin-left: 0; }
}
</style>
