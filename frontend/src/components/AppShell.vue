<script setup lang="ts">
import { useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

function logout() {
  auth.logout()
  void router.push('/login')
}
</script>

<template>
  <el-container class="app-layout">
    <el-header class="app-header">
      <strong>Legal AI Agent</strong>
      <nav>
        <router-link to="/dashboard">我的文档</router-link>
        <router-link to="/documents/upload">上传合同</router-link>
        <span>{{ auth.username || '当前用户' }}</span>
        <el-button link type="primary" @click="logout">退出</el-button>
      </nav>
    </el-header>
    <el-main>
      <div class="page-container">
        <slot />
      </div>
    </el-main>
  </el-container>
</template>
