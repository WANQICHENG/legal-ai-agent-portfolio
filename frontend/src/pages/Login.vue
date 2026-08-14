<script setup lang="ts">
import axios from 'axios'
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'

import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const form = reactive({ username: '', password: '' })
const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function getErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<{ message?: string }>(error)) return '登录失败'
  return error.response?.data?.message || '登录失败'
}

async function submit() {
  if (!(await formRef.value?.validate())) return
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/dashboard'
    await router.push(redirect)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="login-page">
    <section class="login-shell" aria-label="Legal AI Agent 登录">
      <div class="login-intro">
        <div class="login-brand">
          <span class="brand-mark brand-mark-light">L</span>
          <span>Legal AI Agent</span>
        </div>
        <div class="login-intro-copy">
          <p class="eyebrow light">CONTRACT INTELLIGENCE</p>
          <h1>AI 驱动的合同风险审查平台</h1>
          <p>以清晰、可读的方式呈现合同风险，辅助企业和法律专业人士快速完成初步审查。</p>
        </div>
        <div class="capability-line">合同审查 · 风险识别 · 法律分析</div>
      </div>

      <div class="login-panel">
        <div class="login-panel-heading">
          <p class="eyebrow">WELCOME BACK</p>
          <h2>登录</h2>
          <p>进入您的合同审查工作台</p>
        </div>
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" size="large" placeholder="请输入用户名" autocomplete="username" />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input v-model="form.password" size="large" type="password" placeholder="请输入密码" show-password autocomplete="current-password" />
          </el-form-item>
          <el-button native-type="submit" type="primary" size="large" :loading="loading" class="full-width">登录</el-button>
        </el-form>
      </div>
    </section>
  </main>
</template>
