<script setup lang="ts">
import axios from 'axios'
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type UploadFile, type UploadFiles } from 'element-plus'

import { getReviewOptions, uploadDocument } from '@/api/documents'
import AppShell from '@/components/AppShell.vue'
import type {
  ReviewModeId,
  ReviewOptions,
  SceneSkillId,
} from '@/types/api'

const router = useRouter()
const selectedFile = ref<File>()
const reviewOptions = ref<ReviewOptions>()
const selectedSkillId = ref<SceneSkillId>('generic')
const reviewMode = ref<ReviewModeId>('comprehensive')
const focusDimensions = ref<string[]>([])
const customReviewText = ref('')
const loading = ref(false)
const optionsLoading = ref(false)

const selectedSkill = computed(() =>
  reviewOptions.value?.skills.find((item) => item.id === selectedSkillId.value),
)
const availableReviewModes = computed(() => {
  const modes = reviewOptions.value?.review_modes ?? []
  return selectedSkillId.value === 'generic'
    ? modes.filter((item) => item.id === 'comprehensive')
    : modes
})
const selectedReviewMode = computed(() =>
  availableReviewModes.value.find((item) => item.id === reviewMode.value),
)
const focusOptions = computed(() => selectedSkill.value?.review_dimensions ?? [])

const fileTypeLabel = computed(() => {
  if (!selectedFile.value) return '-'
  if (selectedFile.value.type === 'application/pdf') return 'PDF'
  if (selectedFile.value.type === 'text/plain') return 'TXT'
  return selectedFile.value.name.split('.').pop()?.toUpperCase() || '文件'
})

watch(selectedSkillId, () => {
  const allowed = new Set(focusOptions.value.map((item) => item.id))
  focusDimensions.value = focusDimensions.value.filter((item) => allowed.has(item))
  customReviewText.value = ''
  if (selectedSkillId.value === 'generic') {
    reviewMode.value = 'comprehensive'
  }
})

watch(reviewMode, (mode) => {
  if (mode !== 'clause_focused') focusDimensions.value = []
  if (mode !== 'custom') customReviewText.value = ''
})

onMounted(async () => {
  optionsLoading.value = true
  try {
    reviewOptions.value = await getReviewOptions()
    if (!reviewOptions.value.skills.some((item) => item.id === selectedSkillId.value)) {
      selectedSkillId.value = reviewOptions.value.skills[0]?.id ?? 'generic'
    }
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '无法加载审查配置'))
  } finally {
    optionsLoading.value = false
  }
})

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function getErrorMessage(error: unknown, fallback = '上传失败'): string {
  if (!axios.isAxiosError<{ message?: string }>(error)) return fallback
  return error.response?.data?.message || fallback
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
  if (!reviewOptions.value || !selectedSkill.value || !selectedReviewMode.value) {
    ElMessage.warning('审查配置尚未加载完成')
    return
  }
  if (reviewMode.value === 'clause_focused' && focusDimensions.value.length === 0) {
    ElMessage.warning('请选择至少一个需要重点审查的条款类型。')
    return
  }
  const customTopic = customReviewText.value.trim()
  if (reviewMode.value === 'custom' && !customTopic) {
    ElMessage.warning('请输入需要重点关注的审查内容。')
    return
  }
  loading.value = true
  try {
    const task = await uploadDocument(selectedFile.value, {
      skillId: selectedSkillId.value,
      reviewMode: reviewMode.value,
      focusDimensions: reviewMode.value === 'clause_focused'
        ? focusDimensions.value
        : [],
      customTopics: reviewMode.value === 'custom' ? [customTopic] : [],
    })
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
        <p class="eyebrow">新建审查</p>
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
          <el-form-item label="合同类型">
            <el-select
              v-model="selectedSkillId"
              class="full-width"
              :disabled="loading || optionsLoading"
              placeholder="请选择合同类型"
            >
              <el-option
                v-for="option in reviewOptions?.skills ?? []"
                :key="option.id"
                :label="option.label"
                :value="option.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="审查模式">
            <el-select
              v-model="reviewMode"
              class="full-width"
              :disabled="loading || optionsLoading"
              placeholder="请选择审查模式"
            >
              <el-option
                v-for="option in availableReviewModes"
                :key="option.id"
                :label="option.label"
                :value="option.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item
            v-if="reviewMode === 'clause_focused'"
            label="重点关注"
            class="focus-form-item"
          >
            <el-checkbox-group v-model="focusDimensions" class="focus-dimensions">
              <el-checkbox
                v-for="dimension in focusOptions"
                :key="dimension.id"
                :value="dimension.id"
                border
              >
                {{ dimension.label }}
              </el-checkbox>
            </el-checkbox-group>
          </el-form-item>

          <el-form-item v-if="reviewMode === 'custom'" label="自定义关注内容">
            <el-input
              v-model="customReviewText"
              type="textarea"
              :rows="3"
              maxlength="120"
              show-word-limit
              resize="vertical"
              placeholder="请输入需要重点关注的审查内容"
              :disabled="loading"
            />
          </el-form-item>

          <div class="review-description">
            <strong>{{ selectedReviewMode?.label ?? '审查配置' }}</strong>
            <p>{{ selectedReviewMode?.description ?? '正在加载可用审查配置。' }}</p>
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
            :disabled="!selectedFile || !reviewOptions || loading || optionsLoading"
            @click="submit"
          >
            开始 AI 审查
          </el-button>
        </el-form>
      </el-card>

      <aside class="upload-guide" aria-label="审查流程说明">
        <p class="eyebrow">审查流程</p>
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
