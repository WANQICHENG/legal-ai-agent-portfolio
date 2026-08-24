export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export interface LoginResponse {
  token: string
}

export interface DocumentItem {
  id: number
  userId: number
  filename: string
  documentId: string
  status: string
  createdAt: string
  taskId: number | null
}

export interface UploadTask {
  documentId: number
  vectorDocumentId: string
  taskId: number
  status: TaskStatus
}

export type TaskStatus = 'PENDING' | 'PROCESSING' | 'SUCCESS' | 'FAILED'

export interface AnalysisTask {
  id: number
  status: TaskStatus
  progress: string
  result: string | null
}

export type LegalRiskLevel = 'critical' | 'high' | 'medium' | 'low' | 'unknown'

export interface ContractEvidence {
  document_id: string
  filename: string
  page: number | null
  chunk_index: number
  quote: string
}

export interface LegalRiskIssue {
  clause: string
  risk: string
  severity: LegalRiskLevel
  evidence: ContractEvidence[]
  suggestion: string
}


export interface ContractReportSource {
  type?: 'contract'
  document_id: string
  filename: string
  page: number | null
  chunk_index: number
}

export interface LegalReportSource {
  type: 'legal'
  citation_id?: string
  evidence_id?: string
  article_id?: string
  law_name: string
  article_number: string
  status: 'active' | 'repealed' | 'unknown'
  effective_date?: string
  source: string
}

export type ReportSource = ContractReportSource | LegalReportSource

export interface LegalRiskReport {
  summary: string
  risk_level: LegalRiskLevel
  issues: LegalRiskIssue[]
  recommendations: string[]
  sources: ReportSource[]
}

export interface AgentSkillChatResponse {
  skill: string
  analysis: LegalRiskReport
  sources: ReportSource[]
}
