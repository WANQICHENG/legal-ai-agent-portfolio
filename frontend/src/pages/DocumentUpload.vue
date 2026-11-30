<script setup lang="ts">
import { uiErrorMessage } from '@/utils/uiError'
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type UploadFile, type UploadFiles } from 'element-plus'

import { getReviewOptions, uploadDocument } from '@/api/documents'
import { resolveReviewType } from '@/api/review-types'
import ReviewTypeSelector from '@/components/ReviewTypeSelector.vue'
import type { ProductReviewSelection } from '@/types/review-types'
import AppShell from '@/components/AppShell.vue'
import type {
  ReviewModeId,
  ReviewOptions,
  SceneSkillId,
} from '@/types/api'

const router = useRouter()
const selectedFile = ref<File>()
const professionalEntry = ref(true)
const productSelection = ref<ProductReviewSelection | null>(null)
const reviewPerspective = ref<'neutral' | 'party_a' | 'party_b'>('neutral')
const submissionError = ref('')
const perspectiveAvailable = computed(() => productSelection.value?.reviewMode === 'comprehensive'
  && ['party_a', 'party_b'].every(id => reviewOptions.value?.review_modes.some(mode => mode.id === id)))
watch(() => [productSelection.value?.reviewTypeId, productSelection.value?.reviewMode, professionalEntry.value], () => {
  reviewPerspective.value = 'neutral'
})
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
  return uiErrorMessage(error, fallback)
}

function handleChange(uploadFile: UploadFile, _uploadFiles: UploadFiles) {
  const file = uploadFile.raw
  if (file && (!/\.(pdf|txt)$/i.test(file.name) || file.size === 0)) {
    ElMessage.warning('请选择非空 PDF 或 TXT 合同文件。')
    selectedFile.value = undefined
    return
  }
  selectedFile.value = file
}

function handleRemove() {
  selectedFile.value = undefined
}

async function submit() {
  submissionError.value = ''
  if (professionalEntry.value) {
    if (!selectedFile.value || !productSelection.value) {
      ElMessage.warning('请选择合同文件，并完成审查类型、模式和条款配置。')
      return
    }
    loading.value = true
    try {
      const selection = await resolveReviewType(productSelection.value)
      if (reviewPerspective.value !== 'neutral' && perspectiveAvailable.value) {
        selection.reviewMode = reviewPerspective.value
      }
      const task = await uploadDocument(selectedFile.value, selection)
      ElMessage.success('专业审查任务已创建')
      await router.push(`/tasks/${task.taskId}`)
    } catch (error: unknown) {
      submissionError.value = getErrorMessage(error, '无法创建审查任务，请稍后重试。')
      ElMessage.error(submissionError.value)
    } finally {
      loading.value = false
    }
    return
  }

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
    submissionError.value = getErrorMessage(error)
    ElMessage.error(submissionError.value)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AppShell>
    <div class="page-heading upload-heading">
      <div>
        <p class="eyebrow">新建合同审查</p>
        <h1>创建专业合同审查</h1>
        <p>选择合同 → 确认审查范围 → 开始分析。一次提交，沿报告逐项核对依据。</p>
      </div>
      <el-button @click="router.push('/dashboard')">返回合同列表</el-button>
    </div>

    <ol class="setup-journey" aria-label="新建审查步骤">
      <li :class="{ ready: selectedFile }"><span>01</span><div><strong>上传合同</strong><small>{{ selectedFile ? '文件已选择 · 下一步确认范围' : '选择文本型 PDF / TXT' }}</small></div></li>
      <li><span>02</span><div><strong>确认审查配置</strong><small>合同类型、审查模式与视角</small></div></li>
      <li><span>03</span><div><strong>开始分析</strong><small>{{ loading ? '正在提交，请勿重复操作' : '确认后提交，进入分析进度' }}</small></div></li>
    </ol>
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
          <div class="upload-primary-text">拖拽 PDF 合同到此处</div>
          <div class="upload-secondary-text">或点击选择文件</div>
          <template #tip>
            <div class="upload-tip">支持文本型 PDF 和 TXT 文件</div>
          </template>
        </el-upload>

        <div v-if="selectedFile" class="selected-file" aria-label="已选择文件">
          <span class="file-mark large" aria-hidden="true">{{ fileTypeLabel }}</span>
          <div class="selected-file-main">
            <strong :title="selectedFile.name">{{ selectedFile.name }}</strong>
            <span>{{ formatFileSize(selectedFile.size) }} · {{ fileTypeLabel }} · {{ loading ? '正在提交' : '已选择，尚未上传' }}</span>
          </div>
          <el-button link type="danger" :disabled="loading" @click="handleRemove">移除</el-button>
        </div>

        <el-divider />
        <p class="setup-instruction">确认下方审查配置后点击开始分析。文件将在提交时上传，页面会转入任务进度。</p>

        <el-form label-position="top">
          <el-form-item>
            <el-switch v-model="professionalEntry" :disabled="loading"
              active-text="专业审查" inactive-text="兼容入口：通用 / 甲乙方 / 自定义" />
          </el-form-item>
          <ReviewTypeSelector
            v-if="professionalEntry"
            :disabled="loading"
            @update:model-value="productSelection = $event"
          />
          <template v-else>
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
          </template>
          <el-form-item v-if="professionalEntry" label="审查视角">
            <el-radio-group v-model="reviewPerspective" :disabled="loading">
              <el-radio-button value="neutral">平衡审查</el-radio-button>
              <el-radio-button value="party_a" :disabled="!perspectiveAvailable">甲方</el-radio-button>
              <el-radio-button value="party_b" :disabled="!perspectiveAvailable">乙方</el-radio-button>
            </el-radio-group>
            <p class="perspective-help">甲乙方视角使用现有立场审查模式，仅在综合审查下可选；不与风险扫描或条款专项叠加。</p>
          </el-form-item>
          <el-alert v-if="submissionError" :title="submissionError" type="error" :closable="false" show-icon />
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
            :disabled="!selectedFile || loading || (professionalEntry ? !productSelection : !reviewOptions || optionsLoading)"
            @click="submit"
          >
            开始合同审查
          </el-button>
        </el-form>
      </el-card>

      <aside class="upload-guide" aria-label="审查流程说明">
        <p class="eyebrow">您的审查流程</p>
        <h2>一份合同，一条清晰链路。</h2>
        <p class="upload-state" role="status">{{ loading ? '正在提交合同…' : selectedFile ? '文件就绪 · 等待确认并提交' : '从选择合同开始' }}</p>
        <ol>
          <li><span>1</span><div><strong>上传合同</strong><p>选择文本型 PDF 或 TXT 文件</p></div></li>
          <li><span>2</span><div><strong>确认审查配置</strong><p>选择合同类型、审查范围和适用视角</p></div></li>
          <li><span>3</span><div><strong>等待分析结果</strong><p>任务状态自动更新，不重复提交</p></div></li>
          <li><span>4</span><div><strong>核对依据与结论</strong><p>筛选风险、展开详情，并查看已有会话</p></div></li>
        </ol>
      </aside>
    </div>
  </AppShell>
</template>

<style scoped>
.setup-journey { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; padding: 18px 22px; margin: 0 0 24px; list-style: none; background: #edf3f5; border: 1px solid #dce6ea; border-radius: 10px; }.setup-journey li { display: flex; gap: 12px; align-items: center; }.setup-journey li > span { display: grid; place-items: center; width: 30px; height: 30px; flex: 0 0 30px; border: 1px solid #aec3cd; border-radius: 50%; color: #668596; font-size: 10px; }.setup-journey strong { display: block; font-size: 12px; color: #33566c; }.setup-journey small { display: block; margin-top: 5px; font-size: 10px; color: #6b8593; line-height: 1.7; }.setup-journey .ready > span { background: #dfede8; border-color: #92b7ac; color: #366f5f; }.upload-state { color: #537584; padding: 12px; background: #f0f6f8; border-radius: 6px; font-size: 12px; line-height: 1.7; margin: -6px 0 24px; }
@media (min-width: 901px) { .upload-guide { position: sticky; top: 24px; } }
@media (max-width: 600px) { .setup-journey { grid-template-columns: 1fr; } }
.setup-instruction, .perspective-help { color: #677d8f; font-size: 12px; line-height: 1.8; }
.perspective-help { width: 100%; margin-bottom: 0; }
</style>
