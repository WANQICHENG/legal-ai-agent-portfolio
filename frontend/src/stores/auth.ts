import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { login as loginRequest } from '@/api/auth'
import { TOKEN_KEY } from '@/api/http'

function parseUsername(token: string): string {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')))
    return typeof payload.sub === 'string' ? payload.sub : ''
  } catch {
    return ''
  }
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  const username = computed(() => parseUsername(token.value))
  const isAuthenticated = computed(() => Boolean(token.value))

  async function login(usernameValue: string, password: string) {
    const result = await loginRequest(usernameValue, password)
    token.value = result.token
    localStorage.setItem(TOKEN_KEY, result.token)
  }

  function logout() {
    token.value = ''
    localStorage.removeItem(TOKEN_KEY)
  }

  return { token, username, isAuthenticated, login, logout }
})
