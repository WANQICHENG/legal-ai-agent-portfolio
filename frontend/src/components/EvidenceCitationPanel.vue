<script setup lang="ts">
import { computed } from 'vue'
import TrustStatusBadge from '@/components/TrustStatusBadge.vue'
import { displayContentHash, publicSourceDomain } from '@/utils/trustPresentation'
import type { ContractEvidence, LegalReportSource, LegalRiskIssue } from '@/types/api'
const props = defineProps<{ issue: LegalRiskIssue; legalSources: LegalReportSource[]; selectedEvidenceKey: string | null; evidenceActionMessage: (evidence: ContractEvidence) => string }>()
defineEmits<{ viewSource: [evidence: ContractEvidence] }>()
const references = computed(() => [...new Set(props.issue.legal_citation_ids ?? [])].map(id => ({
  id, matches: props.legalSources.filter(source => source.citation_id === id),
})))
const sourceLabels = { active: '来源标记为现行', repealed: '来源标记为已废止', unknown: '来源状态未知' }
</script>
<template>
  <section class="evidence-citation" aria-label="合同证据与法律引用">
    <section class="trust-section" aria-label="合同依据详情">
      <div class="section-heading"><h4>合同依据</h4><span>回到原文，核对这项风险</span></div>
      <p class="trust-note">未提供验证状态。查看原文不等于证据已验证。</p>
      <article v-for="(evidence,index) in issue.evidence" :key="index" class="evidence-item">
        <div class="source-title"><span class="source-icon" aria-hidden="true">文</span><div><strong>{{ issue.clause }}</strong><p>{{ evidence.page && evidence.page > 0 ? `第 ${evidence.page} 页` : evidence.page === null ? '页码未提供' : '页码无效' }} · {{ evidence.filename }}</p></div></div>
        <el-button link type="primary" :disabled="!!evidenceActionMessage(evidence)" @click="$emit('viewSource', evidence)">查看合同原文</el-button>
        <p v-if="evidenceActionMessage(evidence)" class="unavailable">{{ evidenceActionMessage(evidence) }}</p>
        <details class="technical-details"><summary>技术详情</summary>
          <dl><div><dt>片段定位</dt><dd>{{ evidence.chunk_index >= 0 ? '#' + evidence.chunk_index : '未提供' }}</dd></div><div><dt>证据 ID</dt><dd>未提供（片段定位不等同于证据 ID）</dd></div></dl>
          <TrustStatusBadge label="证据验证" /><p class="trust-note">引文未在此展开；可打开原合同自行核对。</p>
        </details>
      </article>
      <p v-if="!issue.evidence.length" class="unavailable">当前风险未提供合同片段定位，请对照原合同人工查找。</p>
    </section>
    <section class="trust-section" aria-label="本项法律依据">
      <div class="section-heading"><h4>法律参考</h4><span>与该风险关联的已有来源</span></div>
      <article v-for="reference in references" :key="reference.id" class="legal-citation">
        <template v-if="reference.matches.length === 1">
          <h5>{{ reference.matches[0]!.law_name }} · {{ reference.matches[0]!.article_number }}</h5>
          <p class="trust-note">{{ reference.matches[0]!.source }}</p>
        </template>
        <p v-else class="unavailable">{{ reference.matches.length ? '来源记录不唯一，需人工核对。' : '引用来源缺失，暂无法确认法律参考。' }}</p>
        <p class="trust-note">验证状态：未提供。来源存在不表示法律结论已验证。</p>
        <details class="technical-details"><summary>技术详情</summary>
          <p class="reference-id">引用编号：{{ reference.id }}</p>
          <template v-if="reference.matches.length === 1">
            <dl>
              <div><dt>法律证据编号</dt><dd>{{ reference.matches[0]!.evidence_id || '未提供' }}</dd></div>
              <div><dt>条文编号</dt><dd>{{ reference.matches[0]!.article_id || '未提供' }}</dd></div>
              <div><dt>生效日期</dt><dd>{{ reference.matches[0]!.effective_date || '未提供' }}</dd></div>
              <div><dt>版本</dt><dd>{{ reference.matches[0]!.version || '未提供' }}</dd></div>
              <div><dt>来源域名</dt><dd>{{ publicSourceDomain(reference.matches[0]!.source_url) || '未提供可展示的公开域名' }}</dd></div>
            </dl>
            <TrustStatusBadge label="来源效力" :value="sourceLabels[reference.matches[0]!.status]" />
            <p class="trust-note">来源指纹仅为已有元数据，不表示界面执行了完整性验证。</p>
            <code>{{ displayContentHash(reference.matches[0]!.content_hash) || '未提供可展示的内容指纹' }}</code>
          </template>
          <div class="trust-fields"><TrustStatusBadge label="来源验证" /><TrustStatusBadge label="完整性验证" /></div>
        </details>
      </article>
      <p v-if="!references.length" class="unavailable">暂无可用法律依据。{{ issue.requires_legal_evidence ? '该事项需要法律依据，请进一步人工核对。' : '' }}</p>
    </section>
  </section>
</template>
<style scoped>
.evidence-citation { display: grid; gap: 24px; min-width: 0; }
.section-heading { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; }h4 { margin: 0; font-size: 16px; color: #3f4564; }.section-heading span { font-size: 12px; color: #7d849a; }
.evidence-item, .legal-citation { background: #f9faff; border: 1px solid #e5e8f4; border-radius: 14px; padding: 18px; margin-top: 12px; min-width: 0; }
.source-title { display: flex; align-items: start; gap: 12px; margin-bottom: 10px; }.source-title > div { min-width: 0; }.source-title strong { font-size: 15px; font-weight: 600; line-height: 1.7; color: #46516c; }.source-title p { margin: 4px 0; font-size: 13px; line-height: 1.8; color: #798197; overflow-wrap: anywhere; }
.source-icon { display: grid; place-items: center; width: 34px; height: 38px; flex-shrink: 0; border-radius: 9px; background: #eaeefd; color: #6670b3; font-size: 13px; }
.trust-note, .unavailable { font-size: 13px; line-height: 1.8; color: #768095; }.unavailable { padding: 12px; background: #f3f5fa; border-radius: 10px; }
.technical-details { margin-top: 14px; padding-top: 12px; border-top: 1px solid #e6e9f2; color: #788096; }.technical-details summary { cursor: pointer; font-size: 13px; }.technical-details summary:focus-visible { outline: 2px solid #8274c9; outline-offset: 3px; }
dl { display: grid; gap: 9px; }dl > div { display: grid; grid-template-columns: 100px minmax(0,1fr); gap: 10px; font-size: 12px; }dd { margin: 0; overflow-wrap: anywhere; }.reference-id { font-size: 12px; overflow-wrap: anywhere; }code { display: block; overflow-wrap: anywhere; font-size: 12px; }.trust-fields { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
h5 { font-size: 15px; margin: 0 0 8px; line-height: 1.8; color: #46516c; }
</style>
