import { http } from './http'
import type { ApiResponse } from '@/types/api'

export type ApprovalStatus = 'CREATED' | 'PENDING' | 'APPROVED' | 'REJECTED' | 'EXPIRED' | 'CANCELLED'
export type ApprovalDecision = 'APPROVE' | 'REJECT'
export interface Approval {
  approvalId: string; conversationId: string; status: ApprovalStatus
  requestedAction: string; findingId: string | null
  createdAt: string | null; expiresAt: string | null; decidedAt: string | null
}
const statuses = ['CREATED', 'PENDING', 'APPROVED', 'REJECTED', 'EXPIRED', 'CANCELLED']
function readApproval(value: Approval, id: string, conversationId: string): Approval {
  if (!value || value.approvalId !== id || value.conversationId !== conversationId || !statuses.includes(value.status)) {
    throw new Error('Approval unavailable')
  }
  const text = (value: unknown) => typeof value === 'string' && value.length <= 128 ? value : null
  // Retain only fields used for human review; never retain run IDs or internal payloads.
  return { approvalId: id, conversationId, status: value.status,
    requestedAction: text(value.requestedAction) ?? '', findingId: text(value.findingId),
    createdAt: text(value.createdAt), expiresAt: text(value.expiresAt), decidedAt: text(value.decidedAt) }
}
export async function getApproval(id: string, conversationId: string): Promise<Approval> {
  return readApproval((await http.get<ApiResponse<Approval>>(`/approvals/${encodeURIComponent(id)}`)).data.data, id, conversationId)
}
export async function decideApproval(id: string, conversationId: string, decision: ApprovalDecision, comment: string): Promise<Approval> {
  if (!['APPROVE', 'REJECT'].includes(decision) || comment.length > 500) throw new Error('Invalid decision')
  const body = { decision, ...(comment.trim() ? { comment: comment.trim() } : {}) }
  return readApproval((await http.post<ApiResponse<Approval>>(`/approvals/${encodeURIComponent(id)}/decision`, body)).data.data, id, conversationId)
}
