import type { ApiResponse, LoginResponse } from '@/types/api'

import { http } from './http'

export async function login(username: string, password: string): Promise<LoginResponse> {
  const response = await http.post<ApiResponse<LoginResponse>>('/auth/login', {
    username,
    password,
  })
  return response.data.data
}
