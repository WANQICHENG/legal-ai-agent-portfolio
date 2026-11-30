import axios from 'axios'
import type { ConversationTurn } from '@/api/conversations'
import type { ApprovalStatus } from '@/api/approvals'

export const approvalStatusLabels: Record<ApprovalStatus, string> = {
  CREATED: '待提交审核', PENDING: '待审核', APPROVED: '已批准', REJECTED: '已拒绝', EXPIRED: '已过期', CANCELLED: '已取消',
}
const actionLabels: Record<string, string> = {
  CONFIRM_HIGH_RISK_FINDING: '确认高风险发现', RELEASE_REPORT: '发布审查报告', FURTHER_ANALYSIS: '进一步分析',
}
export function approvalActionLabel(action: string): string {
  return Object.hasOwn(actionLabels, action) ? actionLabels[action]! : '操作信息未提供'
}
export function approvalDate(value: string | null): string {
  return value && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(value)
    ? value.replace('T', ' ').slice(0, 19) : '未提供'
}
export function latestApprovalReference(turns: ConversationTurn[], conversationId: string): string | null {
  const events = turns.filter(turn => turn.role === 'SYSTEM_EVENT' && turn.status === 'COMPLETED'
    && (!turn.conversationId || turn.conversationId === conversationId)
    && /^APPROVAL_(REQUESTED|APPROVED|REJECTED|EXPIRED|CANCELLED)$/.test(turn.message))
    .sort((a, b) => b.sequenceNumber - a.sequenceNumber)
  for (const event of events) {
    const reference = event.responseReference?.match(/^approval:([a-zA-Z0-9_-]{1,100})$/)
    if (reference) return reference[1]!
  }
  return null
}
export function approvalError(cause: unknown): string {
  const status = axios.isAxiosError(cause) ? cause.response?.status : undefined
  if (status === 401) return '登录已失效，请重新登录。'
  if (status === 403) return '当前账号无权处理此审核。'
  if (status === 404) return '未找到此审核，请刷新会话记录。'
  if (status === 409) return '该审核已处理或状态已变化，请刷新后查看最新状态。'
  if (status === 400 || status === 422) return '审核内容不符合要求，请检查备注长度并刷新状态。'
  return '操作结果暂未确认，请刷新审核状态；系统不会自动重试。'
}
