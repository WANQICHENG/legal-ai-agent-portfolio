<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'

import { listDocuments } from '@/api/documents'
import AppShell from '@/components/AppShell.vue'
import { useAuthStore } from '@/stores/auth'
import type { DocumentItem } from '@/types/api'

const auth = useAuthStore()
const router = useRouter()
const documents = ref<DocumentItem[]>([])
const loading = ref(false)

async function loadDocuments() {
  loading.value = true
  try {
    documents.value = await listDocuments()
  } catch {
    ElMessage.error('文档列表加载失败')
  } finally {
    loading.value = false
  }
}

function viewReport(document: DocumentItem) {
  if (document.taskId === null) {
    ElMessage.info('暂无分析任务')
    return
  }

  void router.push(`/tasks/${document.taskId}`)
}

onMounted(loadDocuments)
</script>

<template>
  <AppShell>
    <div class="page-heading">
      <div>
        <h1>控制台</h1>
        <p>当前用户：{{ auth.username || '-' }}</p>
      </div>
      <el-button type="primary" @click="router.push('/documents/upload')">上传合同</el-button>
    </div>
    <el-card>
      <template #header>我的文档</template>
      <el-table v-loading="loading" :data="documents" empty-text="暂无文档">
        <el-table-column prop="filename" label="文件名" min-width="220" />
        <el-table-column prop="status" label="状态" width="130" />
        <el-table-column prop="createdAt" label="上传时间" min-width="190" />
        <el-table-column prop="documentId" label="向量文档 ID" min-width="260" />
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="viewReport(row)">查看报告</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </AppShell>
</template>
