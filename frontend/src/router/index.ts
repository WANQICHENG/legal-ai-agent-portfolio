import { createRouter, createWebHistory } from 'vue-router'

import { TOKEN_KEY } from '@/api/http'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'landing', component: () => import('@/pages/Landing.vue'), meta: { public: true } },
    { path: '/login', name: 'login', component: () => import('@/pages/Login.vue'), meta: { public: true } },
    { path: '/dashboard', name: 'dashboard', component: () => import('@/pages/Dashboard.vue') },
    { path: '/documents/upload', name: 'document-upload', component: () => import('@/pages/DocumentUpload.vue') },
    { path: '/conversations/:id', name: 'conversation-detail', component: () => import('@/pages/ConversationDetail.vue'), props: true },
    { path: '/tasks/:id', name: 'task-detail', component: () => import('@/pages/TaskDetail.vue'), props: true },
  ],
})

router.beforeEach((to) => {
  const authenticated = Boolean(localStorage.getItem(TOKEN_KEY))
  if (!to.meta.public && !authenticated) return { name: 'login', query: { redirect: to.fullPath } }
  if (to.name === 'login' && authenticated) return { name: 'dashboard' }
  return true
})

export default router
