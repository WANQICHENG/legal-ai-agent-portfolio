<script setup lang="ts">
import { uiErrorMessage } from '@/utils/uiError'
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'

import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const loginError = ref('')
const form = reactive({ username: '', password: '' })
const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function getErrorMessage(error: unknown): string {
  return uiErrorMessage(error, '登录暂不可用，请确认账号信息或稍后重试。')
}

async function submit() {
  if (!(await formRef.value?.validate())) return
  loading.value = true
  loginError.value = ''
  try {
    await auth.login(form.username, form.password)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/dashboard'
    await router.push(redirect)
  } catch (error: unknown) {
    const message = getErrorMessage(error)
    loginError.value = message
    ElMessage.error(message)
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="login-page">
    <section class="login-shell" aria-label="法律智能审查助手 登录">
      <div class="login-intro">
        <div class="login-brand">
          <span class="brand-mark brand-mark-light">审</span>
          <span>法律智能审查助手</span>
        </div>
        <div class="login-intro-copy">
          <p class="eyebrow light">智能合同审查</p>
          <h1>智能辅助的合同风险审查平台</h1>
          <p>以清晰、可读的方式呈现合同风险，辅助企业和法律专业人士快速完成初步审查。</p>
        </div>
        <ul class="login-capabilities">
          <li>基于合同原文的证据审查</li>
          <li>结构化法律风险与修改建议</li>
          <li>合同定位与已有引用状态展示</li>
        </ul>
      </div>

      <div class="login-panel">
        <div class="login-panel-heading">
          <p class="eyebrow">欢迎回来</p>
          <h2>登录</h2>
          <p>登录合同审查工作台</p>
          <router-link to="/" class="login-home-link">← 返回产品首页</router-link>
        </div>
        <el-form ref="formRef" :model="form" :rules="rules" label-position="top" @submit.prevent="submit">
          <el-alert
            v-if="loginError"
            class="login-error"
            :title="loginError"
            type="error"
            :closable="false"
            show-icon
          />
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" size="large" placeholder="请输入用户名" autocomplete="username" autofocus />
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
