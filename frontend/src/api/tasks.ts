import type { AnalysisTask, ApiResponse } from '@/types/api'

import { http } from './http'

export async function getTask(id: string): Promise<AnalysisTask> {
  const response = await http.get<ApiResponse<AnalysisTask>>(`/tasks/${id}`)
  return response.data.data
}
