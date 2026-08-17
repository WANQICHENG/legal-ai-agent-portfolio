<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoute } from 'vue-router'

import { listDocuments } from '@/api/documents'
import { getTask } from '@/api/tasks'
import AppShell from '@/components/AppShell.vue'
import PdfPreview from '@/components/PdfPreview.vue'
import type {
  AnalysisTask,
  ContractEvidence,
  DocumentItem,
  LegalRiskIssue,
  LegalRiskLevel,
  TaskStatus,
} from '@/types/api'

type TagType = 'danger' | 'warning' | 'success' | 'info'

interface ReportSource {
  documentId: string
  filename: string
  page: number | null
  chunkIndex: number
}

interface LegalRiskReport {
  summary: string
  riskLevel: LegalRiskLevel
  issues: LegalRiskIssue[]
  recommendations: string[]
  sources: ReportSource[]
}

interface RiskPresentation {
  label: string
  code: string
  tagType: TagType
  color: string
}

interface StatusPresentation {
  label: string
  type: TagType
}

const props = defineProps<{ id: string }>()
const route = useRoute()
const task = ref<AnalysisTask>()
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
let timer: number | undefined

const reviewStages = ['文档解析', '法律条款检索', '风险识别', '生成审查报告']

const riskPresentations: Record<LegalRiskLevel, RiskPresentation> = {
  critical: { label: '严重风险', code: 'CRITICAL', tagType: 'danger', color: '#dc2626' },
  high: { label: '高风险', code: 'HIGH', tagType: 'danger', color: '#e05252' },
  medium: { label: '中风险', code: 'MEDIUM', tagType: 'warning', color: '#d97706' },
  low: { label: '低风险', code: 'LOW', tagType: 'success', color: '#16a34a' },
  unknown: { label: '待评估', code: 'UNKNOWN', tagType: 'info', color: '#64748b' },
}

const statusPresentations: Record<TaskStatus, StatusPresentation> = {
  PENDING: { label: '等待分析', type: 'info' },
  PROCESSING: { label: '分析中', type: 'warning' },
  SUCCESS: { label: '分析完成', type: 'success' },
  FAILED: { label: '分析失败', type: 'danger' },
}

const statusPresentation = computed<StatusPresentation>(() => (
  task.value ? statusPresentations[task.value.status] : { label: '加载中', type: 'info' }
))
const report = computed<LegalRiskReport | null>(() => parseReport(task.value?.result))
const overallRisk = computed(() => riskPresentations[report.value?.riskLevel ?? 'unknown'])
const progressPercentage = computed(() => {
  const value = Number.parseInt(task.value?.progress ?? '0', 10)
  return Number.isNaN(value) ? 0 : Math.min(100, Math.max(0, value))
})
const severityDistribution = computed(() => {
  const issues = report.value?.issues ?? []
  return {
    high: issues.filter((issue) => issue.severity === 'critical' || issue.severity === 'high').length,
    medium: issues.filter((issue) => issue.severity === 'medium').length,
    low: issues.filter((issue) => issue.severity === 'low').length,
  }
})
const isPdfDocument = computed(() => currentDocument.value?.filename.toLowerCase().endsWith('.pdf') ?? false)

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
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
      const documentId = readString(source, 'document_id')
      const filename = readString(source, 'filename')
      const page = readEvidencePage(source)
      const chunkIndex = readNonNegativeInteger(source, 'chunk_index')
      if (!documentId || !filename || page === undefined || chunkIndex === null) return null
      return { documentId, filename, page, chunkIndex }
    })
    .filter((source): source is ReportSource => source !== null)

  return [...new Map(
    sources.map((source) => [
      `${source.documentId}:${source.page ?? 'none'}:${source.chunkIndex}`,
      source,
    ]),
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
      riskLevel: normalizeRiskLevel(root.risk_level),
      issues: parseIssues(root.issues),
      recommendations: parseRecommendations(root.recommendations),
      sources: parseSources(root.sources),
    }
  } catch {
    return null
  }
}

function formatEvidencePage(page: number | null): string {
  if (page === null) return '页码不可用'
  return page < 1 ? '页码无效' : `第 ${page} 页`
}

function formatRiskNumber(index: number): string {
  return String(index + 1).padStart(2, '0')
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
})
onBeforeUnmount(stopPolling)
</script>

<template>
  <AppShell>
    <div class="report-page" v-loading="loading && !task">
      <div class="report-heading">
        <div>
          <el-button class="back-link" link @click="$router.push('/dashboard')">← 返回合同列表</el-button>
          <h1>合同风险报告</h1>
          <span class="task-number">任务编号 #{{ id }}</span>
        </div>
        <el-tag v-if="task" :type="statusPresentation.type" effect="light" size="large">
          {{ statusPresentation.label }}
        </el-tag>
      </div>

      <template v-if="task?.status === 'PENDING' || task?.status === 'PROCESSING'">
        <el-card shadow="never" class="content-card processing-card">
          <div class="processing-heading">
            <span class="processing-mark" aria-hidden="true">AI</span>
            <div>
              <h2>AI 正在审查合同</h2>
              <p>系统正在处理您的合同，页面将每 2 秒自动刷新。</p>
            </div>
          </div>
          <el-progress :percentage="progressPercentage" :stroke-width="10" />
          <div class="review-stage-list" aria-label="合同审查流程说明">
            <div v-for="(stage, index) in reviewStages" :key="stage" class="review-stage">
              <span>{{ index + 1 }}</span>
              <strong>{{ stage }}</strong>
            </div>
          </div>
          <p class="stage-note">以上为标准分析流程说明，实际执行阶段以系统任务进度为准。</p>
        </el-card>
      </template>

      <template v-else-if="task?.status === 'FAILED'">
        <el-card shadow="never" class="content-card failed-card">
          <div class="failed-mark" aria-hidden="true">!</div>
          <h2>分析失败</h2>
          <p>系统未能完成本次合同审查。</p>
          <div class="error-detail">
            <strong>错误详情</strong>
            <p>{{ task.result || '暂未提供失败原因' }}</p>
          </div>
          <div class="failed-actions">
            <el-button @click="$router.push('/dashboard')">返回合同列表</el-button>
            <el-button type="primary" @click="$router.push('/documents/upload')">重新上传合同</el-button>
          </div>
        </el-card>
      </template>

      <template v-else-if="task?.status === 'SUCCESS' && report">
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

            <el-card shadow="never" class="content-card overview-card" :style="{ '--risk-color': overallRisk.color }">
              <div class="overview-layout">
                <div class="overall-risk">
                  <p class="section-kicker">总体风险</p>
                  <div class="overall-risk-title">
                    <span class="risk-dot" aria-hidden="true"></span>
                    <strong>{{ overallRisk.label }}</strong>
                    <el-tag :type="overallRisk.tagType" size="large">{{ overallRisk.code }}</el-tag>
                  </div>
                  <p>发现 <strong>{{ report.issues.length }}</strong> 项风险</p>
                </div>
                <div class="risk-distribution" aria-label="风险严重程度分布">
                  <div><span class="distribution-dot high"></span><span>高风险</span><strong>{{ severityDistribution.high }}</strong></div>
                  <div><span class="distribution-dot medium"></span><span>中风险</span><strong>{{ severityDistribution.medium }}</strong></div>
                  <div><span class="distribution-dot low"></span><span>低风险</span><strong>{{ severityDistribution.low }}</strong></div>
                </div>
              </div>
            </el-card>

            <el-card shadow="never" class="content-card report-section">
              <template #header><div class="section-title"><span></span><h2>合同摘要</h2></div></template>
              <p class="summary-text">{{ report.summary }}</p>
            </el-card>

            <el-card v-if="report.recommendations.length" shadow="never" class="content-card report-section">
              <template #header><div class="section-title"><span></span><h2>总体建议</h2></div></template>
              <ul class="recommendation-list">
                <li v-for="(recommendation, index) in report.recommendations" :key="`${index}-${recommendation}`">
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
              <el-empty v-if="!report.issues.length" description="未发现明确风险事项" />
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
                      <h4>证据原文</h4>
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
                                @click="viewEvidence(evidence)"
                              >
                                查看原文
                              </el-button>
                            </div>
                          </div>
                          <p class="citation-location">Chunk #{{ evidence.chunk_index }}</p>
                          <blockquote>“{{ evidence.quote }}”</blockquote>
                          <p v-if="evidenceActionMessage(evidence)" class="citation-action-note">
                            {{ evidenceActionMessage(evidence) }}
                          </p>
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

            <el-card shadow="never" class="content-card report-section sources-section">
              <template #header><div class="section-title"><span></span><h2>分析依据</h2></div></template>
              <el-empty v-if="!report.sources.length" description="报告未返回来源信息" :image-size="72" />
              <div v-else class="source-grid">
                <div
                  v-for="source in report.sources"
                  :key="`${source.documentId}:${source.page ?? 'none'}:${source.chunkIndex}`"
                  class="source-item"
                >
                  <span class="file-mark large" aria-hidden="true">DOC</span>
                  <div>
                    <strong :title="source.filename">{{ source.filename }}</strong>
                    <p>{{ formatEvidencePage(source.page) }} · Chunk #{{ source.chunkIndex }}</p>
                  </div>
                </div>
              </div>
            </el-card>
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
.report-heading { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; margin-bottom: 24px; }
.report-heading h1 { margin: 8px 0 4px; }
.back-link { padding: 0; color: var(--text-secondary); }
.back-link:hover { color: var(--el-color-primary); }
.task-number { color: var(--text-tertiary); font-size: 13px; }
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
.stage-note { margin: 18px 0 0; color: var(--text-tertiary); font-size: 12px; }
.failed-card { text-align: center; }
.failed-mark { display: grid; place-items: center; width: 52px; height: 52px; margin: 0 auto 18px; border-radius: 50%; color: #dc2626; background: #fef2f2; font-size: 24px; font-weight: 700; }
.error-detail { margin-top: 28px; padding: 16px; border: 1px solid #fecaca; border-radius: var(--radius-sm); text-align: left; background: #fff8f8; }
.error-detail strong { color: #991b1b; font-size: 13px; }
.error-detail p { margin: 8px 0 0; color: #7f1d1d; line-height: 1.7; overflow-wrap: anywhere; white-space: pre-line; }
.failed-actions { display: flex; justify-content: center; gap: 12px; margin-top: 24px; }

@media (max-width: 1020px) {
  .success-layout { grid-template-columns: 1fr; }
  .pdf-column { position: static; }
}

@media (max-width: 767px) {
  .report-heading { align-items: flex-start; }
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
