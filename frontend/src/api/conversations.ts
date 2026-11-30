import { parseFollowUpAnswer } from '@/utils/followUpAnswer'
import { http } from './http'
import type { ApiResponse } from '@/types/api'

export interface ConversationSummary { conversationId: string; status: string; updatedAt: string }
export interface ConversationInfo extends ConversationSummary {
  taskId: number | null; documentId: number | null
  skillId?: string; skillVersion?: string; reviewMode?: string; focusDimensions?: string[]
}
export interface ConversationTurn { turnId: string; conversationId?: string; responseReference?: string | null; sequenceNumber: number; role: string; message: string; status: string; createdAt: string }
export interface ConversationMessageResult { userTurn: ConversationTurn; assistantTurn: ConversationTurn }
export async function listTaskConversations(taskId: string): Promise<ConversationSummary[]> {
  return (await http.get<ApiResponse<ConversationSummary[]>>(`/tasks/${encodeURIComponent(taskId)}/conversations`)).data.data
}
export async function createTaskConversation(taskId: string): Promise<{ conversationId: string }> {
  return (await http.post<ApiResponse<{ conversationId: string }>>(`/tasks/${encodeURIComponent(taskId)}/conversations`)).data.data
}
export async function getConversation(id: string): Promise<ConversationInfo> {
  return (await http.get<ApiResponse<ConversationInfo>>(`/conversations/${encodeURIComponent(id)}`)).data.data
}
export async function getConversationTurns(id: string): Promise<ConversationTurn[]> {
  return (await http.get<ApiResponse<ConversationTurn[]>>(`/conversations/${encodeURIComponent(id)}/messages`)).data.data
}
export async function sendConversationMessage(id: string, message: string): Promise<ConversationMessageResult> {
  const text = message.trim()
  if (!text || text.length > 8000) throw new Error('Invalid message')
  const result = (await http.post<ApiResponse<ConversationMessageResult>>(
    `/conversations/${encodeURIComponent(id)}/messages`, { message: text }, { timeout: 180000 },
  )).data.data
  const validTurn = (turn: ConversationTurn | undefined, role: string) => turn
    && turn.conversationId === id && turn.role === role && turn.status === 'COMPLETED'
    && typeof turn.turnId === 'string' && !!turn.turnId
    && typeof turn.message === 'string' && Number.isInteger(turn.sequenceNumber)
  if (!result || !validTurn(result.userTurn, 'USER') || !validTurn(result.assistantTurn, 'ASSISTANT')) {
    throw new Error('Conversation response unavailable')
  }
  // Do not retain provider payloads or the duplicate raw response envelope.
  return { userTurn: result.userTurn, assistantTurn: result.assistantTurn }
}

export async function sendFollowUpMessage(id: string, message: string, findingIndex?: number): Promise<ConversationMessageResult> {
  const text = message.trim()
  if (!text || text.length > 8000 || (findingIndex !== undefined && (!Number.isInteger(findingIndex) || findingIndex < 0 || findingIndex > 9999))) throw new Error('Invalid message')
  const result = (await http.post<ApiResponse<ConversationMessageResult>>(
    `/conversations/${encodeURIComponent(id)}/follow-up`, { message: text, ...(findingIndex === undefined ? {} : { findingIndex }) }, { timeout: 180000 },
  )).data.data
  const valid = (turn: ConversationTurn | undefined, role: string) => turn?.conversationId === id && turn.role === role
    && turn.status === 'COMPLETED' && !!turn.turnId && Number.isInteger(turn.sequenceNumber) && typeof turn.message === 'string'
  if (!result || !valid(result.userTurn, 'USER') || !valid(result.assistantTurn, 'ASSISTANT') || !parseFollowUpAnswer(result.assistantTurn.message)) throw new Error('Conversation response unavailable')
  return { userTurn: result.userTurn, assistantTurn: result.assistantTurn }
}
