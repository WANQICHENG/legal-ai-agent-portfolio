<script setup lang="ts">
import { computed } from 'vue'
import type { ContractEvidence } from '@/types/api'
import type { FollowUpAnswer } from '@/utils/followUpAnswer'
const props = defineProps<{ answer: FollowUpAnswer; evidenceActionMessage?: (evidence: ContractEvidence) => string }>()
const revision = computed(() => props.answer.answer.startsWith('以下为建议文本，不是合同现有原文'))
defineEmits<{ viewSource: [evidence: ContractEvidence] }>()
</script>
<template>
  <div class="follow-up-answer" data-testid="natural-answer">
    <h3 class="answer-heading">{{ revision ? '修改建议版本' : '分析结果' }}</h3>
    <p v-if="revision" class="revision-notice">以下内容为修改建议，不是合同原文。</p>
    <details v-if="revision && answer.contract_references.length" class="original-excerpts"><summary>对照原条款所在合同片段</summary><p class="reference-note">以下仅展示检索返回的原合同片段，可能包含相邻条款。验证状态：未提供。</p><blockquote v-for="ref in answer.contract_references" :key="ref.evidence_id">{{ ref.quote }}</blockquote></details>
    <h4 v-if="revision">建议替换</h4>
    <p class="answer-text">{{ answer.answer }}</p>
    <div v-if="answer.contract_references.length" class="answer-references">
      <h4>相关合同位置</h4>
      <div v-for="ref in answer.contract_references" :key="ref.evidence_id" class="answer-reference">
        <span class="reference-location">{{ ref.page ? `第 ${ref.page} 页` : '页码未提供' }} · {{ ref.clause || `片段 ${ref.chunk_index}` }}</span>
        <el-button link type="primary" :disabled="!evidenceActionMessage || !!evidenceActionMessage(ref)" :title="evidenceActionMessage?.(ref) || '定位不表示验证通过'" @click="$emit('viewSource', ref)">查看合同原文</el-button>
      </div>
      <small>验证状态：未提供。定位仅供原文对照。</small>
    </div>
    <div v-if="answer.legal_citations.length" class="answer-references">
      <h4>法律参考</h4>
      <p v-for="cite in answer.legal_citations" :key="cite.citation_id">{{ cite.law_name }} · {{ cite.article_number }}</p>
      <small>验证状态：未提供。已有引用不等同于法律结论已获验证。</small>
    </div>
    <p v-else class="reference-empty">暂无可用法律依据</p>
  </div>
</template>
<style scoped>
.answer-text { white-space: pre-wrap; line-height: 1.85; font-size: 16px; margin: 0; overflow-wrap: anywhere; }
.answer-references { margin-top: 18px; padding-top: 12px; border-top: 1px solid #ececf5; font-size: 14px; color: #656e89; }
h4 { margin: 0 0 8px; font-size: 14px; }.answer-reference { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; margin: 6px 0; }.answer-references small { font-size: 12px; color: #788098; }
.answer-heading { margin: 0 0 14px; font-size: 18px; color: #303955; }
.revision-notice { padding: 12px 14px; border-left: 3px solid #7564d6; background: #f3f1ff; border-radius: 8px; color: #574b86; font-size: 14px; line-height: 1.8; }
.original-excerpts { margin: 16px 0; border: 1px solid #e6e8f3; border-radius: 12px; padding: 12px 14px; }
.original-excerpts summary { cursor: pointer; font-size: 14px; color: #5d6480; }
.original-excerpts blockquote { margin: 12px 0 0; padding-left: 12px; border-left: 2px solid #d5daed; white-space: pre-wrap; font-size: 14px; line-height: 1.8; color: #545f77; max-height: 220px; overflow: auto; }
.reference-note, .reference-empty { font-size: 13px; line-height: 1.8; color: #778097; }
.answer-reference { border: 1px solid #e7e9f5; background: #f8f9ff; border-radius: 10px; padding: 10px 12px; }
</style>
