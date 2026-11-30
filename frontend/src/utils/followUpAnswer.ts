import type { ContractEvidence } from '@/types/api'

export interface FollowUpDiscussion { finding_id: string; finding_index: number; clause: string; risk_category: string; severity: string }
export interface FollowUpAnswer {
  response_type: 'follow_up_answer'; answer: string; related_finding_id: string | null
  discussion: FollowUpDiscussion | null
  contract_references: (ContractEvidence & { evidence_id: string; clause: string })[]
  legal_citations: { citation_id: string; law_name: string; article_number: string }[]
  status: 'COMPLETED'
}
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
export function parseFollowUpAnswer(value: unknown): FollowUpAnswer | null {
  try {
    const v: unknown = typeof value === 'string' ? JSON.parse(value) : value
    if (!record(v) || v.response_type !== 'follow_up_answer' || v.status !== 'COMPLETED'
      || typeof v.answer !== 'string' || !v.answer.trim() || v.answer.length > 6400
      || !Array.isArray(v.contract_references) || v.contract_references.length > 6
      || !Array.isArray(v.legal_citations) || v.legal_citations.length > 5) return null
    const refs: FollowUpAnswer['contract_references'] = []
    for (const r of v.contract_references) {
      if (!record(r) || typeof r.document_id !== 'string' || typeof r.filename !== 'string'
        || typeof r.quote !== 'string' || typeof r.chunk_index !== 'number' || !Number.isInteger(r.chunk_index) || r.chunk_index < 0
        || !(r.page === null || (typeof r.page === 'number' && Number.isInteger(r.page) && r.page > 0))) return null
      refs.push({ document_id: r.document_id, filename: r.filename, quote: r.quote,
        chunk_index: r.chunk_index, page: r.page, evidence_id: typeof r.evidence_id === 'string' ? r.evidence_id : '', clause: typeof r.clause === 'string' ? r.clause : '' })
    }
    const citations: FollowUpAnswer['legal_citations'] = []
    for (const r of v.legal_citations) {
      if (!record(r) || typeof r.citation_id !== 'string' || typeof r.law_name !== 'string' || typeof r.article_number !== 'string') return null
      citations.push({ citation_id: r.citation_id, law_name: r.law_name, article_number: r.article_number })
    }
    const d = v.discussion
    const discussion = record(d) && typeof d.finding_id === 'string' && Number.isInteger(d.finding_index)
      && typeof d.clause === 'string' && typeof d.risk_category === 'string' && typeof d.severity === 'string'
      ? { finding_id: d.finding_id, finding_index: d.finding_index as number, clause: d.clause, risk_category: d.risk_category, severity: d.severity } : null
    return { response_type: 'follow_up_answer', answer: v.answer, status: 'COMPLETED',
      related_finding_id: typeof v.related_finding_id === 'string' ? v.related_finding_id : null,
      discussion, contract_references: refs, legal_citations: citations }
  } catch { return null }
}
