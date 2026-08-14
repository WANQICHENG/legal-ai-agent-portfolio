<script setup lang="ts">
import axios from 'axios'
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type UploadFile, type UploadFiles } from 'element-plus'

import { uploadDocument } from '@/api/documents'
import AppShell from '@/components/AppShell.vue'

const router = useRouter()
const selectedFile = ref<File>()
const skill = ref('commercial-legal.review')
const loading = ref(false)

const fileTypeLabel = computed(() => {
  if (!selectedFile.value) return '-'
  if (selectedFile.value.type === 'application/pdf') return 'PDF'
  if (selectedFile.value.type === 'text/plain') return 'TXT'
  return selectedFile.value.name.split('.').pop()?.toUpperCase() || '文件'
})

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function getErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<{ message?: string }>(error)) return '上传失败'
  return error.response?.data?.message || '上传失败'
}

function handleChange(uploadFile: UploadFile, _uploadFiles: UploadFiles) {
  selectedFile.value = uploadFile.raw
}

function handleRemove() {
  selectedFile.value = undefined
}

async function submit() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择 PDF 或 TXT 文件')
    return
  }
  loading.value = true
  try {
    const task = await uploadDocument(selectedFile.value, skill.value)
    ElMessage.success('上传成功，分析任务已创建')
    await router.push(`/tasks/${task.taskId}`)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AppShell>
    <div class="page-heading upload-heading">
      <div>
        <p class="eyebrow">NEW REVIEW</p>
        <h1>上传合同</h1>
        <p>上传 PDF 或 TXT 合同，系统将自动进行法律风险审查。</p>
      </div>
      <el-button @click="router.push('/dashboard')">返回合同列表</el-button>
    </div>

    <div class="upload-layout">
      <el-card shadow="never" class="content-card upload-card">
        <template #header>
          <div class="card-heading">
            <div>
              <h2>合同文件</h2>
              <p>请上传需要进行风险审查的合同原文</p>
            </div>
            <el-tag type="info" effect="plain">PDF / TXT</el-tag>
          </div>
        </template>

        <el-upload
          class="contract-uploader"
          drag
          action="#"
          accept=".pdf,.txt,application/pdf,text/plain"
          :auto-upload="false"
          :limit="1"
          :show-file-list="false"
          :disabled="loading"
          :on-change="handleChange"
          :on-remove="handleRemove"
        >
          <div class="upload-symbol" aria-hidden="true">↑</div>
          <div class="upload-primary-text">拖拽文件到此处</div>
          <div class="upload-secondary-text">或点击选择文件</div>
          <template #tip>
            <div class="upload-tip">支持文本型 PDF 和 TXT 文件</div>
          </template>
        </el-upload>

        <div v-if="selectedFile" class="selected-file" aria-label="已选择文件">
          <span class="file-mark large" aria-hidden="true">{{ fileTypeLabel }}</span>
          <div class="selected-file-main">
            <strong :title="selectedFile.name">{{ selectedFile.name }}</strong>
            <span>{{ formatFileSize(selectedFile.size) }} · {{ fileTypeLabel }}</span>
          </div>
          <el-button link type="danger" :disabled="loading" @click="handleRemove">移除</el-button>
        </div>

        <el-divider />

        <el-form label-position="top">
          <el-form-item label="审查类型">
            <el-select v-model="skill" class="full-width" :disabled="loading">
              <el-option label="合同综合审查" value="commercial-legal.review" />
            </el-select>
          </el-form-item>
          <div class="review-description">
            <strong>合同综合审查</strong>
            <p>识别合同条款中的潜在风险，并生成结构化审查报告与修改建议。</p>
          </div>
          <el-alert
            class="legal-notice"
            title="AI 审查结果仅用于辅助法律分析，不替代律师的专业判断。"
            type="info"
            :closable="false"
            show-icon
          />
          <el-button
            class="submit-review-button"
            type="primary"
            size="large"
            :loading="loading"
            :disabled="!selectedFile || loading"
            @click="submit"
          >
            开始 AI 审查
          </el-button>
        </el-form>
      </el-card>

      <aside class="upload-guide" aria-label="审查流程说明">
        <p class="eyebrow">HOW IT WORKS</p>
        <h2>审查流程</h2>
        <ol>
          <li><span>1</span><div><strong>上传合同</strong><p>选择文本型 PDF 或 TXT 文件</p></div></li>
          <li><span>2</span><div><strong>AI 分析</strong><p>解析合同并识别潜在法律风险</p></div></li>
          <li><span>3</span><div><strong>查看报告</strong><p>阅读风险事项与修改建议</p></div></li>
        </ol>
      </aside>
    </div>
  </AppShell>
</template>
