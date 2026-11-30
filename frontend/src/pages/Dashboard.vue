<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import { deleteDocument, listDocuments } from '@/api/documents'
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
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = 8
const deletingId = ref<number | null>(null)

const statistics = computed(() => ({
  total: documents.value.length,
  success: documents.value.filter((document) => normalizeStatus(document.status) === 'SUCCESS').length,
  processing: documents.value.filter((document) => {
    const status = normalizeStatus(document.status)
    return status === 'PROCESSING' || status === 'PENDING'
  }).length,
  failed: documents.value.filter((document) => normalizeStatus(document.status) === 'FAILED').length,
}))

const filteredDocuments = computed(() => {
  const keyword = searchQuery.value.trim().toLowerCase()
  return keyword
    ? documents.value.filter((document) => document.filename.toLowerCase().includes(keyword))
    : documents.value
})
const pagedDocuments = computed(() =>
  filteredDocuments.value.slice((currentPage.value - 1) * pageSize, currentPage.value * pageSize),
)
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

async function deleteRecord(document: DocumentItem) {
  try {
    await ElMessageBox.confirm(
      '删除后，合同记录、分析结果、原始文件及向量数据将被永久删除。请确认是否继续。',
      '删除检测记录？',
      {
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger',
      },
    )
  } catch {
    return
  }

  deletingId.value = document.id
  try {
    await deleteDocument(document.id)
    documents.value = documents.value.filter((item) => item.id !== document.id)
    const maximumPage = Math.max(1, Math.ceil(filteredDocuments.value.length / pageSize))
    currentPage.value = Math.min(currentPage.value, maximumPage)
    ElMessage.success('检测记录已删除')
  } catch (cause: unknown) {
    const forbiddenOrMissing = axios.isAxiosError(cause) && cause.response?.status === 404
    ElMessage.error(forbiddenOrMissing ? '该记录不存在或您无权操作。' : '删除失败，请稍后重试。')
  } finally {
    deletingId.value = null
  }
}

onMounted(loadDocuments)
</script>

<template>
  <AppShell>
    <div class="page-heading dashboard-heading">
      <div>
        <p class="eyebrow">合同审查工作台</p>
        <h1>合同工作台</h1>
        <p>从合同到风险，再到依据。开始一份新审查，或继续阅读已有报告。</p>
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

      <div v-if="documents.length" class="contract-toolbar">
        <el-input
          v-model="searchQuery"
          clearable
          placeholder="搜索合同名称"
          @input="currentPage = 1"
        />
      </div>
      <div v-if="documents.length || loading" class="table-scroll">
        <el-table v-loading="loading" :data="pagedDocuments" empty-text="未找到匹配合同" class="contract-table">
          <el-table-column label="ID" width="82">
            <template #default="{ row }">
              <span class="record-id">#{{ row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column label="合同名称" min-width="280">
            <template #default="{ row }">
              <div class="document-name-cell">
                <span class="file-mark" aria-hidden="true">合同</span>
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
          <el-table-column label="操作" width="190" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.taskId !== null" link type="primary" @click="viewReport(row)">查看报告</el-button>
              <el-button v-else link disabled>暂无报告</el-button>
              <el-button
                link
                type="danger"
                :loading="deletingId === row.id"
                @click="deleteRecord(row)"
              >删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="filteredDocuments.length > pageSize" class="contract-pagination">
          <el-pagination
            v-model:current-page="currentPage"
            background
            layout="prev, pager, next"
            :page-size="pageSize"
            :total="filteredDocuments.length"
          />
        </div>
      </div>

      <el-empty v-else :image-size="88" description="暂无合同">
        <p class="empty-hint">上传第一份合同开始合同审查</p>
        <el-button type="primary" @click="goToUpload">上传合同</el-button>
      </el-empty>
    </el-card>
  </AppShell>
</template>
