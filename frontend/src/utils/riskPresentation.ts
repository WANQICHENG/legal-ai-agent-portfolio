import type { LegalRiskIssue, LegalRiskLevel } from '@/types/api'

export const riskLevelLabels: Record<LegalRiskLevel, string> = {
  critical: '严重风险', high: '高风险', medium: '中风险', low: '低风险', unknown: '待评估',
}

/** Presentation counts only; never infer an overall rating or reclassify an issue. */
export function categoryDistribution(issues: readonly LegalRiskIssue[]) {
  const counts = new Map<string | null, number>()
  for (const issue of issues) {
    const category = issue.risk_category || null
    counts.set(category, (counts.get(category) ?? 0) + 1)
  }
  return Array.from(counts, ([category, count]) => ({ category, count,
    label: riskCategoryLabel(category),
    percent: issues.length ? count / issues.length * 100 : 0,
  })).sort((a, b) => b.count - a.count)
}

/** Labels only. Keep the original category keys for filters and runtime contracts. */
const categoryLabels: Record<string, string> = {
  SERVICE_SUSPENSION: '服务暂停风险', AUTO_RENEWAL: '自动续期风险', LIABILITY: '责任限制风险',
  PAYMENT: '付款风险', TERMINATION: '合同终止风险', DATA_PROTECTION: '数据保护风险',
  SLA: '服务水平风险', SERVICE_LEVEL: '服务水平风险', DELIVERY: '服务交付风险',
  CONFIDENTIAL_INFORMATION: '保密信息风险', CONFIDENTIALITY: '保密义务风险', DURATION: '义务期限风险',
  RETURN_DESTRUCTION: '返还与销毁风险', INTELLECTUAL_PROPERTY: '知识产权风险',
  DISPUTE_RESOLUTION: '争议解决风险', GOVERNING_LAW: '适用法律风险', COMPLIANCE: '合规风险',
  INDEMNIFICATION: '赔偿风险', FORCE_MAJEURE: '不可抗力风险', ACCEPTANCE: '验收风险',
  SUBCONTRACTING: '分包风险', CHANGE_CONTROL: '变更管理风险', SCOPE: '服务范围风险',
}
export function riskCategoryLabel(category: string | null | undefined): string {
  if (!category) return '未分类（报告未提供）'
  const key = category.toUpperCase().replace(/_RISK$/, '')
  return Object.hasOwn(categoryLabels, key) ? categoryLabels[key]! : '其他风险（报告分类）'
}
