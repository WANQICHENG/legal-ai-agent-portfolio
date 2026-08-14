<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()
const userInitial = computed(() => (auth.username?.trim().charAt(0) || 'U').toUpperCase())

function logout() {
  auth.logout()
  void router.push('/login')
}
</script>

<template>
  <el-container class="app-layout">
    <el-header class="app-header">
      <div class="header-inner">
        <router-link class="brand" to="/dashboard" aria-label="返回合同工作台">
          <span class="brand-mark">L</span>
          <span class="brand-copy">
            <strong>Legal AI Agent</strong>
            <small>Contract Intelligence</small>
          </span>
        </router-link>

        <nav class="primary-nav" aria-label="主导航">
          <router-link to="/dashboard">我的合同</router-link>
          <router-link to="/documents/upload">上传合同</router-link>
        </nav>

        <div class="user-area">
          <span class="user-avatar" aria-hidden="true">{{ userInitial }}</span>
          <span class="user-name" :title="auth.username || '当前用户'">{{ auth.username || '当前用户' }}</span>
          <el-button class="logout-button" link @click="logout">退出</el-button>
        </div>
      </div>
    </el-header>
    <el-main class="app-main">
      <div class="page-container">
        <slot />
      </div>
    </el-main>
  </el-container>
</template>
