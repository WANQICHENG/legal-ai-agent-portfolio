<script setup lang="ts">
import { computed } from 'vue'
import type { LegalRiskIssue } from '@/types/api'
import { riskLevelLabels } from '@/utils/riskPresentation'
const props = defineProps<{ issues: LegalRiskIssue[] }>()
defineEmits<{ open: [index: number] }>()
// Reading shortcuts only: preserve the report's ordering, values and complete list.
const highlights = computed(() => props.issues.slice(0, 3))
</script>
<template>
  <section v-if="highlights.length" class="report-highlights" aria-label="报告重点速览">
    <div class="highlights-heading"><h2>报告重点速览</h2><span>快速定位重点事项</span></div>
    <p>按报告顺序展示前 {{ highlights.length }} 项，非新的优先级判断。点击跳转到完整详情。</p>
    <ol><li v-for="(issue, index) in highlights" :key="index"><button type="button" :data-highlight-index="index" @click="$emit('open', index)"><span class="highlight-number">{{ String(index + 1).padStart(2, '0') }}</span><strong>{{ issue.clause }}</strong><span class="highlight-severity">{{ riskLevelLabels[issue.severity] }}</span><span aria-hidden="true">↗</span></button></li></ol>
  </section>
</template>
<style scoped>
.report-highlights { margin-top: 20px; padding: 20px; border: 1px solid #d9e5ea; border-radius: 12px; background: #f3f8fa; }.highlights-heading { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }.highlights-heading h2 { margin: 0; font-size: 16px; color: #36576c; }.highlights-heading > span { font-size: 9px; color: #6a8898; letter-spacing: .1em; }p { font-size: 11px; color: #6a808c; line-height: 1.8; margin: 10px 0; }ol { margin: 0; padding: 0; list-style: none; }li + li { border-top: 1px solid #dce7ed; }button { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto 14px; align-items: center; gap: 10px; width: 100%; text-align: left; border: 0; background: transparent; color: #35566c; padding: 13px 0; cursor: pointer; }button:hover { background: #eaf2f6; }button strong { font-weight: 550; font-size: 12px; overflow-wrap: anywhere; line-height: 1.8; }.highlight-number { font-size: 11px; color: #7a93a1; }.highlight-severity { font-size: 11px; }
</style>
