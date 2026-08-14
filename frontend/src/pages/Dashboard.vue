<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { listDocuments } from '@/api/documents'
import AppShell from '@/components/AppShell.vue'
import type { DocumentItem } from '@/types/api'

type TagType = 'success' | 'warning' | 'info' | 'danger'

interface StatusPresentation {
  label: string
  type: TagType
}

const router = useRouter()
const documents = ref<DocumentItem[]>([])
const loading = ref(false)

const statistics = computed(() => ({
  total: documents.value.length,
  success: documents.value.filter((document) => normalizeStatus(document.status) === 'SUCCESS').length,
  processing: documents.value.filter((document) => {
    const status = normalizeStatus(document.status)
    return status === 'PROCESSING' || status === 'PENDING'
  }).length,
  failed: documents.value.filter((document) => normalizeStatus(document.status) === 'FAILED').length,
}))

function normalizeStatus(status: string): string {
  return status.trim().toUpperCase()
}

function getStatusPresentation(status: string): StatusPresentation {
  const presentations: Record<string, StatusPresentation> = {
    SUCCESS: { label: '已完成', type: 'success' },
    PROCESSING: { label: '分析中', type: 'warning' },
    PENDING: { label: '等待分析', type: 'info' },
    FAILED: { label: '分析失败', type: 'danger' },
  }
  return presentations[normalizeStatus(status)] ?? { label: status || '未知状态', type: 'info' }
}

function formatDateTime(value: string): string {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value.replace('T', ' ').slice(0, 16)
  const pad = (part: number) => part.toString().padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

async function loadDocuments() {
  loading.value = true
  try {
    documents.value = await listDocuments()
  } catch {
    ElMessage.error('合同列表加载失败')
  } finally {
    loading.value = false
  }
}

function viewReport(document: DocumentItem) {
  if (document.taskId === null) return
  void router.push(`/tasks/${document.taskId}`)
}

function goToUpload() {
  void router.push('/documents/upload')
}

onMounted(loadDocuments)
</script>

<template>
  <AppShell>
    <div class="page-heading dashboard-heading">
      <div>
        <p class="eyebrow">CONTRACT WORKSPACE</p>
        <h1>合同工作台</h1>
        <p>集中查看合同分析状态与法律风险结果</p>
      </div>
      <el-button type="primary" size="large" @click="goToUpload">上传合同</el-button>
    </div>

    <section class="statistics-grid" aria-label="合同统计">
      <el-card shadow="never" class="stat-card">
        <el-statistic title="合同总数" :value="statistics.total" />
        <span class="stat-accent neutral"></span>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <el-statistic title="已完成" :value="statistics.success" />
        <span class="stat-accent success"></span>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <el-statistic title="分析中" :value="statistics.processing" />
        <span class="stat-accent warning"></span>
      </el-card>
      <el-card shadow="never" class="stat-card">
        <el-statistic title="分析失败" :value="statistics.failed" />
        <span class="stat-accent danger"></span>
      </el-card>
    </section>

    <el-card shadow="never" class="content-card contract-list-card">
      <template #header>
        <div class="card-heading">
          <div>
            <h2>最近合同</h2>
            <p>查看上传记录与分析进度</p>
          </div>
          <span class="record-count">共 {{ documents.length }} 份</span>
        </div>
      </template>

      <div v-if="documents.length || loading" class="table-scroll">
        <el-table v-loading="loading" :data="documents" class="contract-table">
          <el-table-column label="合同名称" min-width="280">
            <template #default="{ row }">
              <div class="document-name-cell">
                <span class="file-mark" aria-hidden="true">DOC</span>
                <span class="document-filename" :title="row.filename">{{ row.filename }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="分析状态" width="140">
            <template #default="{ row }">
              <el-tag :type="getStatusPresentation(row.status).type" effect="light">
                {{ getStatusPresentation(row.status).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="上传时间" min-width="180">
            <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="130" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.taskId !== null" link type="primary" @click="viewReport(row)">查看报告</el-button>
              <el-button v-else link disabled>暂无报告</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <el-empty v-else :image-size="88" description="暂无合同">
        <p class="empty-hint">上传第一份合同开始 AI 审查</p>
        <el-button type="primary" @click="goToUpload">上传合同</el-button>
      </el-empty>
    </el-card>
  </AppShell>
</template>
