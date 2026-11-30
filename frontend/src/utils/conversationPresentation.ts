import axios from 'axios'
import type { ConversationTurn } from '@/api/conversations'
import { parseReport } from './legalReport'

export const followUpSuggestions = ['为什么这是风险？', '合同原文在哪里？', '中国法律依据是什么？', '帮我修改这个条款'] as const
export const conversationStatusLabels: Record<string, string> = { ACTIVE: '会话开放', WAITING_APPROVAL: '等待审批', COMPLETED: '会话已关闭', ARCHIVED: '会话已归档' }
const eventLabels: Record<string, string> = { APPROVAL_REQUESTED: '已提出审批请求', APPROVAL_APPROVED: '审批已通过', APPROVAL_REJECTED: '审批已拒绝', APPROVAL_EXPIRED: '审批已过期', APPROVAL_CANCELLED: '审批已取消' }
export function systemEventLabel(message: string): string {
  return Object.hasOwn(eventLabels, message) ? eventLabels[message]! : '会话状态已更新'
}
export function assistantReport(turn: ConversationTurn) {
  return turn.role === 'ASSISTANT' && turn.status === 'COMPLETED' ? parseReport(turn.message) : null
}
export function validMessage(value: string): boolean { return value.trim().length > 0 && value.trim().length <= 8000 }
export function mergeConversationTurns(current: ConversationTurn[], additions: ConversationTurn[]): ConversationTurn[] {
  return [...new Map([...current, ...additions].map(turn => [turn.turnId, turn])).values()]
    .sort((a, b) => a.sequenceNumber - b.sequenceNumber)
}
export function conversationError(cause: unknown): string {
  if (!axios.isAxiosError(cause)) return '本次回答未能确认，请刷新会话记录后再试。'
  const status = cause.response?.status
  if (status === 401) return '登录已失效，请重新登录后继续。'
  if (status === 403) return '您没有权限访问这段会话。'
  if (status === 404) return '会话或合同不存在，请返回审查报告确认。'
  if (status === 409) return '当前会话或审查配置暂不允许此操作，请刷新状态确认。'
  if (status === 400 || status === 422) return '问题或会话配置不符合要求，请检查后再试。'
  if (status === 429) return '请求较频繁，请稍后再试。'
  if (cause.code === 'ECONNABORTED' || cause.code === 'ETIMEDOUT') return '等待回答超时，服务端可能仍在处理。请先刷新记录，避免重复发送。'
  return '当前 法律助手服务暂不可用，请稍后刷新记录再试。'
}

export function conversationAccessDenied(cause: unknown): boolean {
  return axios.isAxiosError(cause) && [401, 403, 404].includes(cause.response?.status ?? 0)
}
