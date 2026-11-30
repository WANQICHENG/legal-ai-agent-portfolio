<script setup lang="ts">
import { computed } from 'vue'
import type { LegalRiskIssue, LegalRiskLevel } from '@/types/api'
import { categoryDistribution, riskLevelLabels } from '@/utils/riskPresentation'
const props = defineProps<{
  issues: LegalRiskIssue[]; selected: LegalRiskLevel | 'all'
  overallRisk?: LegalRiskLevel; selectedCategory?: string | null
}>()
const emit = defineEmits<{
  select: [value: LegalRiskLevel | 'all']
  selectCategory: [value: string | null | undefined]
}>()
const groups = computed(() => [
  { id: 'all' as const, label: '全部风险', count: props.issues.length },
  ...(['critical', 'high', 'medium', 'low', 'unknown'] as const).map(id => ({
    id, label: riskLevelLabels[id], count: props.issues.filter(issue => issue.severity === id).length,
  })),
])
const categories = computed(() => categoryDistribution(props.issues))
</script>
<template>
  <section class="risk-overview" aria-label="合同风险 Dashboard">
    <div class="overview-heading">
      <div><p class="eyebrow">合同风险与依据</p><h2>风险总览</h2></div>
      <div :class="['overall-risk', overallRisk ?? 'unknown']">
        <span>合同总体风险 · 报告评级</span>
        <strong data-testid="overall-risk">{{ riskLevelLabels[overallRisk ?? 'unknown'] }}</strong>
      </div>
    </div>
    <p class="dashboard-note">评级直接来自报告；以下数量仅统计已返回事项，不重新评估风险。</p>
    <div class="summary-grid" aria-label="严重等级分布">
      <button v-for="group in groups" :key="group.id" type="button" :class="[group.id, { selected: selected === group.id }]" :aria-pressed="selected === group.id" @click="emit('select', group.id)">
        <span>{{ group.label }}</span><strong>{{ group.count }}</strong>
      </button>
    </div>
    <section class="category-distribution" aria-label="风险分类分布">
      <div class="category-heading"><h3>风险分类分布</h3><button type="button" :aria-pressed="selectedCategory === undefined" @click="emit('selectCategory', undefined)">全部分类</button></div>
      <p class="dashboard-note">分类沿用报告原值；条形长度表示事项占比，不代表风险分数。</p>
      <button v-for="item in categories" :key="item.category ?? ''" type="button" class="category-row" :class="{ selected: selectedCategory === item.category }" :aria-pressed="selectedCategory === item.category" @click="emit('selectCategory', item.category)">
        <span class="category-label">{{ item.label }}</span><strong>{{ item.count }} 项</strong>
        <span class="bar-track" aria-hidden="true"><span :style="{ width: item.percent + '%' }"></span></span>
      </button>
      <p v-if="!categories.length" class="dashboard-note">暂无可展示的分类分布。</p>
    </section>
    <p v-if="!issues.length" class="dashboard-note">当前报告未列出风险事项，不代表合同不存在风险。</p>
  </section>
</template>
<style scoped>
.risk-overview { padding: 22px; border: 1px solid #dce6ee; border-top: 3px solid #315d78; border-radius: 12px; background: #fff; }
.overview-heading { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 18px; align-items: center; }
h2 { font-size: 21px; margin: 0; }.eyebrow { font-size: 10px; color: #658096; letter-spacing: .12em; margin: 0 0 8px; }
.overall-risk { padding: 12px 16px; border-radius: 8px; background: #f3f6fa; }.overall-risk span { display: block; font-size: 11px; color: #647c8e; }.overall-risk strong { display: block; margin-top: 5px; font-size: 21px; }
.dashboard-note { color: #64798b; font-size: 12px; line-height: 1.8; }
.summary-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
button { font: inherit; border: 1px solid #e0e7ed; background: #f8fafc; border-radius: 8px; padding: 12px; color: #35536a; cursor: pointer; text-align: left; }
.summary-grid button span { font-size: 12px; }.summary-grid button strong { display: block; font-size: 27px; margin-top: 6px; }
.critical, .high { color: #ad4040; }.medium { color: #946419; }.low { color: #28775a; }
.selected { border-color: #37738f; box-shadow: inset 0 0 0 1px #37738f; background: #edf5fa; }
button:focus-visible { outline: 2px solid #35738f; outline-offset: 2px; }
.category-distribution { border-top: 1px solid #e2eaf0; margin-top: 20px; padding-top: 18px; }
.category-heading { display: flex; justify-content: space-between; align-items: center; gap: 10px; }.category-heading h3 { margin: 0; font-size: 15px; }.category-heading button { padding: 6px 10px; font-size: 12px; }
.category-row { display: grid; width: 100%; grid-template-columns: minmax(0, 1fr) auto; gap: 8px; margin-top: 10px; font-size: 12px; }.category-label { overflow-wrap: anywhere; }.bar-track { grid-column: 1 / -1; height: 6px; border-radius: 3px; background: #e3ebf0; overflow: hidden; }.bar-track > span { display: block; height: 100%; background: #628ba4; border-radius: inherit; }
@media (max-width: 600px) { .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }.risk-overview { padding: 16px; } }
</style>
