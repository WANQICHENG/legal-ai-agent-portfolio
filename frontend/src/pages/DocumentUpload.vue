<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type UploadFile, type UploadFiles } from 'element-plus'

import { uploadDocument } from '@/api/documents'
import AppShell from '@/components/AppShell.vue'

const router = useRouter()
const selectedFile = ref<File>()
const skill = ref('commercial-legal.review')
const loading = ref(false)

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
  } catch (error: any) {
    ElMessage.error(error.response?.data?.message || '上传失败')
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <AppShell>
    <h1>上传合同</h1>
    <el-card class="form-card">
      <el-form label-position="top">
        <el-form-item label="合同文件">
          <el-upload
            drag
            action="#"
            accept=".pdf,.txt,application/pdf,text/plain"
            :auto-upload="false"
            :limit="1"
            :on-change="handleChange"
            :on-remove="handleRemove"
          >
            <div>拖拽文件到此处，或点击选择</div>
            <template #tip>仅支持文本型 PDF 和 TXT</template>
          </el-upload>
        </el-form-item>
        <el-form-item label="分析技能">
          <el-select v-model="skill" class="full-width">
            <el-option label="合同风险审查" value="commercial-legal.review" />
          </el-select>
        </el-form-item>
        <el-button type="primary" :loading="loading" @click="submit">上传并开始分析</el-button>
      </el-form>
    </el-card>
  </AppShell>
</template>
