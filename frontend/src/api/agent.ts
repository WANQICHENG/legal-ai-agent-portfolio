import type { AgentSkillChatResponse, ApiResponse } from '@/types/api'

import { http } from './http'

const AGENT_REQUEST_TIMEOUT_MS = 130_000

export async function askDocumentAgent(
  databaseDocumentId: number,
  question: string,
): Promise<AgentSkillChatResponse> {
  const response = await http.post<ApiResponse<AgentSkillChatResponse>>(
    `/documents/${databaseDocumentId}/agent`,
    { question },
    {
      // The Spring-to-AI read timeout is 120 seconds. Keep this request narrowly
      // bounded just above it without changing the global Axios timeout.
      timeout: AGENT_REQUEST_TIMEOUT_MS,
    },
  )
  return response.data.data
}
