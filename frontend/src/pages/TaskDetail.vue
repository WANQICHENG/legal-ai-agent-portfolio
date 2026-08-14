<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { getTask } from '@/api/tasks'
import AppShell from '@/components/AppShell.vue'
import type { AnalysisTask, TaskStatus } from '@/types/api'

type RiskLevel = 'critical' | 'high' | 'medium' | 'low' | 'unknown'
type TagType = 'danger' | 'warning' | 'success' | 'info'

interface LegalIssue {
  clause: string
  risk: string
  severity: RiskLevel
  evidence: string
  suggestion: string
}

interface ReportSource {
  documentId: string
  filename: string
  chunkCount: number
  uploadedAt: string
}

interface LegalRiskReport {
  summary: string
  riskLevel: RiskLevel
  issues: LegalIssue[]
  recommendations: string[]
  sources: ReportSource[]
}

interface RiskPresentation {
  label: string
  code: string
  icon: string
  tagType: TagType
  progress: number
  color: string
}

const props = defineProps<{ id: string }>()
const task = ref<AnalysisTask>()
const loading = ref(false)
let timer: number | undefined

const riskPresentations: Record<RiskLevel, RiskPresentation> = {
  critical: { label: '严重风险', code: 'CRITICAL', icon: '🔴', tagType: 'danger', progress: 100, color: '#f56c6c' },
  high: { label: '高风险', code: 'HIGH', icon: '🟠', tagType: 'warning', progress: 80, color: '#e6a23c' },
  medium: { label: '中风险', code: 'MEDIUM', icon: '🟡', tagType: 'warning', progress: 55, color: '#eebe77' },
  low: { label: '低风险', code: 'LOW', icon: '🟢', tagType: 'success', progress: 25, color: '#67c23a' },
  unknown: { label: '待评估', code: 'UNKNOWN', icon: '⚪', tagType: 'info', progress: 0, color: '#909399' },
}

const statusType = computed<TagType>(() => {
  const types: Record<TaskStatus, TagType> = {
    PENDING: 'info',
    PROCESSING: 'warning',
    SUCCESS: 'success',
    FAILED: 'danger',
  }
  return task.value ? types[task.value.status] : 'info'
})

const report = computed<LegalRiskReport | null>(() => parseReport(task.value?.result))
const overallRisk = computed(() => riskPresentations[report.value?.riskLevel ?? 'unknown'])

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function readString(record: Record<string, unknown>, key: string, fallback = ''): string {
  const value = record[key]
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function normalizeRiskLevel(value: unknown): RiskLevel {
  if (typeof value !== 'string') return 'unknown'
  const level = value.toLowerCase()
  return level === 'critical' || level === 'high' || level === 'medium' || level === 'low'
    ? level
    : 'unknown'
}

function parseIssues(value: unknown): LegalIssue[] {
  if (!Array.isArray(value)) return []
  return value.filter(isRecord).map((issue) => ({
    clause: readString(issue, 'clause', '未标明具体条款'),
    risk: readString(issue, 'risk', '暂无风险说明'),
    severity: normalizeRiskLevel(issue.severity),
    evidence: readString(issue, 'evidence', '暂无证据说明'),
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
  const grouped = new Map<string, ReportSource>()
  value.filter(isRecord).forEach((source, index) => {
    const filename = readString(source, 'filename', readString(source, 'source', `分析文档 ${index + 1}`))
    const documentId = readString(source, 'document_id', filename)
    const declaredChunks = source.chunk_count
    const chunkCount = typeof declaredChunks === 'number' && declaredChunks > 0 ? declaredChunks : 1
    const uploadedAt = readString(source, 'uploaded_at')
    const existing = grouped.get(documentId)
    if (existing) {
      existing.chunkCount = typeof declaredChunks === 'number'
        ? Math.max(existing.chunkCount, chunkCount)
        : existing.chunkCount + 1
    } else {
      grouped.set(documentId, { documentId, filename, chunkCount, uploadedAt })
    }
  })
  return [...grouped.values()]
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

function formatDate(value: string): string {
  if (!value) return '未提供'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString('zh-CN')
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

onMounted(loadTask)
onBeforeUnmount(stopPolling)
</script>

<template>
  <AppShell>
    <div class="page-heading report-heading">
      <div>
        <el-button link type="primary" @click="$router.push('/dashboard')">← 返回控制台</el-button>
        <h1>合同风险报告</h1>
        <span class="task-number">任务编号：#{{ id }}</span>
      </div>
      <el-tag v-if="task" :type="statusType" size="large">{{ task.status }}</el-tag>
    </div>

    <el-card v-loading="loading && !task">
      <template v-if="task?.status === 'PENDING' || task?.status === 'PROCESSING'">
        <el-alert title="合同正在分析中" description="系统正在解析合同、检索证据并生成风险报告，页面将每 2 秒自动刷新。" type="info" :closable="false" show-icon />
        <el-progress class="task-progress" :percentage="Number.parseInt(task.progress, 10) || 0" :stroke-width="12" />
      </template>

      <template v-else-if="task?.status === 'FAILED'">
        <el-alert title="合同分析失败" :description="task.result || '暂未提供失败原因'" type="error" :closable="false" show-icon />
      </template>

      <template v-else-if="task?.status === 'SUCCESS' && report">
        <el-card shadow="never" class="overview-card">
          <el-row :gutter="24" align="middle">
            <el-col :xs="24" :sm="14">
              <div class="section-label">合同风险等级</div>
              <div class="risk-title">
                <span>{{ overallRisk.icon }}</span>
                <strong>{{ overallRisk.label }}</strong>
                <el-tag :type="overallRisk.tagType" size="large">{{ overallRisk.code }}</el-tag>
              </div>
              <el-progress :percentage="overallRisk.progress" :show-text="false" :color="overallRisk.color" :stroke-width="10" />
            </el-col>
            <el-col :xs="24" :sm="10" class="issue-total">
              <div class="section-label">发现风险</div>
              <strong>{{ report.issues.length }}</strong><span> 项</span>
            </el-col>
          </el-row>
        </el-card>

        <el-card shadow="never" class="report-section">
          <template #header><strong>合同摘要</strong></template>
          <p class="summary-text">{{ report.summary }}</p>
          <template v-if="report.recommendations.length">
            <el-divider content-position="left">总体建议</el-divider>
            <ul class="recommendation-list">
              <li v-for="recommendation in report.recommendations" :key="recommendation">{{ recommendation }}</li>
            </ul>
          </template>
        </el-card>

        <section class="report-section">
          <div class="section-heading">
            <h2>风险事项</h2>
            <el-tag type="info">共 {{ report.issues.length }} 项</el-tag>
          </div>
          <el-empty v-if="!report.issues.length" description="未发现明确风险事项" />
          <div v-else class="issue-list">
            <el-card v-for="(issue, index) in report.issues" :key="`${index}-${issue.clause}`" shadow="hover">
              <template #header>
                <div class="issue-header">
                  <strong>风险 {{ index + 1 }}</strong>
                  <el-tag :type="riskPresentations[issue.severity].tagType">{{ riskPresentations[issue.severity].label }} · {{ riskPresentations[issue.severity].code }}</el-tag>
                </div>
              </template>
              <el-descriptions :column="1" border>
                <el-descriptions-item label="涉及条款">{{ issue.clause }}</el-descriptions-item>
                <el-descriptions-item label="风险说明">{{ issue.risk }}</el-descriptions-item>
                <el-descriptions-item label="严重程度">
                  <el-tag :type="riskPresentations[issue.severity].tagType">
                    {{ riskPresentations[issue.severity].code }}
                  </el-tag>
                </el-descriptions-item>
                <el-descriptions-item label="证据">{{ issue.evidence }}</el-descriptions-item>
                <el-descriptions-item label="修改建议">{{ issue.suggestion }}</el-descriptions-item>
              </el-descriptions>
            </el-card>
          </div>
        </section>

        <el-card shadow="never" class="report-section">
          <template #header><strong>分析依据</strong></template>
          <el-empty v-if="!report.sources.length" description="报告未返回来源信息" :image-size="72" />
          <el-row v-else :gutter="16">
            <el-col v-for="source in report.sources" :key="source.documentId" :xs="24" :md="12">
              <el-card shadow="never" class="source-card">
                <strong>📄 {{ source.filename }}</strong>
                <el-divider />
                <p>文本片段：{{ source.chunkCount }}</p>
                <p>上传时间：{{ formatDate(source.uploadedAt) }}</p>
              </el-card>
            </el-col>
          </el-row>
        </el-card>
      </template>

      <el-alert v-else-if="task?.status === 'SUCCESS'" title="报告格式无法识别" description="分析已完成，但报告内容暂时无法解析，请联系系统管理员。" type="warning" :closable="false" show-icon />
    </el-card>
  </AppShell>
</template>

<style scoped>
.report-heading h1 { margin: 10px 0 4px; }
.task-number, .section-label { color: var(--el-text-color-secondary); }
.overview-card { border-top: 4px solid v-bind('overallRisk.color'); }
.risk-title { display: flex; align-items: center; gap: 12px; margin: 12px 0 18px; font-size: 24px; }
.issue-total { text-align: center; }
.issue-total strong { font-size: 40px; margin-right: 6px; }
.report-section { margin-top: 24px; }
.summary-text { margin: 0; line-height: 1.9; white-space: pre-line; }
.recommendation-list { margin-bottom: 0; line-height: 1.8; }
.section-heading, .issue-header { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.section-heading h2 { margin: 0; }
.issue-list { display: grid; gap: 16px; margin-top: 16px; }
.source-card { margin-bottom: 16px; }
.source-card p { margin: 8px 0 0; color: var(--el-text-color-regular); }
.task-progress { margin-top: 24px; }

@media (max-width: 767px) {
  .report-heading, .issue-header { align-items: flex-start; }
  .risk-title { flex-wrap: wrap; font-size: 20px; }
  .issue-total { margin-top: 24px; text-align: left; }
  :deep(.el-descriptions__label) { width: 92px; }
}
</style>
