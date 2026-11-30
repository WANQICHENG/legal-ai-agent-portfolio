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


export type SceneSkillId =
  | 'generic'
  | 'saas_contract_review'
  | 'nda_review'
  | 'service_agreement_review'

export type ReviewModeId =
  | 'comprehensive'
  | 'party_a'
  | 'party_b'
  | 'clause_focused'
  | 'custom'

export interface ReviewConfigurationInput {
  skillId: SceneSkillId
  reviewMode: ReviewModeId
  focusDimensions: string[]
  customTopics: string[]
}

export interface ReviewDimensionOption {
  id: string
  label: string
}

export interface SceneSkillOption {
  id: SceneSkillId
  label: string
  review_dimensions: ReviewDimensionOption[]
  professional: boolean
}

export interface ReviewModeOption {
  id: ReviewModeId
  label: string
  description: string
  requires_focus_dimensions: boolean
  allows_custom_topics: boolean
}

export interface ReviewOptions {
  skills: SceneSkillOption[]
  review_modes: ReviewModeOption[]
}

export interface ReviewConfigurationMetadata {
  skill_id: SceneSkillId
  review_mode: ReviewModeId
  focus_dimensions: string[]
  custom_topic_count: number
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
  risk_category?: string | null
  requires_legal_evidence?: boolean | null
  legal_citation_ids?: string[]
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
  version?: string
  source_url?: string
  content_hash?: string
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
