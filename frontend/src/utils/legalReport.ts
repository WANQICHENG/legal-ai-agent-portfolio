import type { ContractEvidence, ReportSource, ReviewConfigurationMetadata, LegalRiskIssue, LegalRiskLevel, LegalRiskReport } from '@/types/api'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function parseReviewConfiguration(
  rawResult: string | null | undefined,
): ReviewConfigurationMetadata | null {
  if (!rawResult) return null
  try {
    const parsed: unknown = JSON.parse(rawResult)
    if (!isRecord(parsed) || !isRecord(parsed.review_configuration)) return null
    const configuration = parsed.review_configuration
    const skillId = readString(configuration, 'skill_id')
    const reviewMode = readString(configuration, 'review_mode')
    const focusDimensions = Array.isArray(configuration.focus_dimensions)
      ? configuration.focus_dimensions.filter((value): value is string => typeof value === 'string')
      : []
    const customTopicCount = readNonNegativeInteger(configuration, 'custom_topic_count')
    if (!skillId || !reviewMode || customTopicCount === null) {
      return null
    }
    return {
      skill_id: skillId as ReviewConfigurationMetadata['skill_id'],
      review_mode: reviewMode as ReviewConfigurationMetadata['review_mode'],
      focus_dimensions: focusDimensions,
      custom_topic_count: customTopicCount,
    }
  } catch {
    return null
  }
}

function readString(record: Record<string, unknown>, key: string, fallback = ''): string {
  const value = record[key]
  return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function readNonNegativeInteger(record: Record<string, unknown>, key: string): number | null {
  const value = record[key]
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 ? value : null
}

function readEvidencePage(record: Record<string, unknown>): number | null | undefined {
  if (!Object.prototype.hasOwnProperty.call(record, 'page')) return undefined
  const value = record.page
  if (value === null) return null
  return typeof value === 'number' && Number.isInteger(value) ? value : undefined
}

function normalizeRiskLevel(value: unknown): LegalRiskLevel {
  if (typeof value !== 'string') return 'unknown'
  const level = value.toLowerCase()
  return level === 'critical' || level === 'high' || level === 'medium' || level === 'low'
    ? level
    : 'unknown'
}

function parseEvidence(value: unknown): ContractEvidence[] {
  if (!Array.isArray(value)) return []
  return value
    .filter(isRecord)
    .map((item): ContractEvidence | null => {
      const documentId = readString(item, 'document_id')
      const filename = readString(item, 'filename')
      const page = readEvidencePage(item)
      const chunkIndex = readNonNegativeInteger(item, 'chunk_index')
      const quote = readString(item, 'quote')
      if (!documentId || !filename || page === undefined || chunkIndex === null || !quote) return null
      return {
        document_id: documentId,
        filename,
        page,
        chunk_index: chunkIndex,
        quote,
      }
    })
    .filter((item): item is ContractEvidence => item !== null)
}

function parseIssues(value: unknown): LegalRiskIssue[] {
  if (!Array.isArray(value)) return []
  return value.filter(isRecord).map((issue) => ({
    clause: readString(issue, 'clause', '未标明具体条款'),
    risk: readString(issue, 'risk', '暂无风险说明'),
    severity: normalizeRiskLevel(issue.severity),
    evidence: parseEvidence(issue.evidence),
    suggestion: readString(issue, 'suggestion', '建议由专业律师进一步复核'),
    risk_category: readString(issue, 'risk_category') || null,
    requires_legal_evidence: typeof issue.requires_legal_evidence === 'boolean' ? issue.requires_legal_evidence : null,
    legal_citation_ids: parseRecommendations(issue.legal_citation_ids),
  }))
}

function parseRecommendations(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === 'string' && Boolean(item.trim()))
    : []
}

function parseSources(value: unknown): ReportSource[] {
  if (!Array.isArray(value)) return []
  const sources = value
    .filter(isRecord)
    .map((source): ReportSource | null => {
      if (source.type === 'legal') {
        const lawName = readString(source, 'law_name')
        const articleNumber = readString(source, 'article_number')
        const status = readString(source, 'status')
        const legalSource = readString(source, 'source')
        if (
          !lawName
          || !articleNumber
          || !legalSource
          || (status !== 'active' && status !== 'repealed' && status !== 'unknown')
        ) return null
        return {
          type: 'legal',
          citation_id: readString(source, 'citation_id') || undefined,
          evidence_id: readString(source, 'evidence_id') || undefined,
          article_id: readString(source, 'article_id') || undefined,
          law_name: lawName,
          article_number: articleNumber,
          status,
          effective_date: readString(source, 'effective_date') || undefined,
          version: readString(source, 'version') || undefined,
          source_url: readString(source, 'source_url') || undefined,
          content_hash: readString(source, 'content_hash') || undefined,
          source: legalSource,
        }
      }
      const documentId = readString(source, 'document_id')
      const filename = readString(source, 'filename')
      const page = readEvidencePage(source)
      const chunkIndex = readNonNegativeInteger(source, 'chunk_index')
      if (!documentId || !filename || page === undefined || chunkIndex === null) return null
      return {
        type: 'contract',
        document_id: documentId,
        filename,
        page,
        chunk_index: chunkIndex,
      }
    })
    .filter((source): source is ReportSource => source !== null)

  return [...new Map(
    sources.map((source) => {
      const key = source.type === 'legal'
        ? 'legal:' + (source.citation_id ?? source.article_id ?? source.law_name) + ':' + source.article_number
        : 'contract:' + source.document_id + ':' + (source.page ?? 'none') + ':' + source.chunk_index
      return [key, source]
    }),
  ).values()]
}

export function parseReport(rawResult: string | null | undefined): LegalRiskReport | null {
  if (!rawResult) return null
  try {
    const parsed: unknown = JSON.parse(rawResult)
    if (!isRecord(parsed)) return null
    const root = isRecord(parsed.analysis) ? parsed.analysis : parsed
    if (typeof root.summary !== 'string' || !Array.isArray(root.issues)
      || !Array.isArray(root.recommendations) || !Array.isArray(root.sources)) return null
    return {
      summary: readString(root, 'summary', '暂无合同摘要'),
      risk_level: normalizeRiskLevel(root.risk_level),
      issues: parseIssues(root.issues),
      recommendations: parseRecommendations(root.recommendations),
      sources: parseSources([
        ...(Array.isArray(root.sources) ? root.sources : []),
        ...(root !== parsed && Array.isArray(parsed.sources) ? parsed.sources : []),
      ]),
    }
  } catch {
    return null
  }
}
