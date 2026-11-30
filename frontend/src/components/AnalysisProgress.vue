<script setup lang="ts">
import type { TaskStatus } from '@/types/api'
defineProps<{ status: TaskStatus }>()
const steps = [
  { label: '合同准备', detail: '阅读合同结构与条款' },
  { label: '风险分析', detail: '按已选范围审查' },
  { label: '依据核对', detail: '查看合同与法律来源' },
  { label: '报告整理', detail: '汇总可读的审查结果' },
]
</script>

<template>
  <section class="analysis-progress" aria-live="polite" aria-label="合同审查进度">
    <span class="progress-caption">合同审查进行中</span>
    <h2>{{ status === 'PENDING' ? '合同已接收，等待分析' : '正在分析合同…' }}</h2>
    <p>页面会自动更新，您也可以返回合同列表，稍后查看结果。</p>
    <div class="indeterminate-track" role="progressbar" aria-label="等待审查结果"><span /></div>
    <div class="milestone"><span>✓</span><strong>合同已接收</strong></div>
    <ol><li v-for="(step, index) in steps" :key="step.label"><span class="step-index">{{ String(index + 1).padStart(2, '0') }}</span><div class="step-copy"><strong>{{ step.label }}</strong><span>{{ step.detail }}</span></div><small>等待结果确认</small></li></ol>
    <p class="progress-note">以上为审查流程说明，并非实时逐步完成记录。完成时间取决于合同长度及服务状态，暂无法准确预计。</p>
  </section>
</template>

<style scoped>
.analysis-progress { max-width: 750px; margin: 24px auto; padding: 32px; background: #fff; border: 1px solid #dce5ec; border-radius: 14px; }
.progress-caption { color: #527589; font-size: 11px; letter-spacing: .15em; }
h2 { margin: 12px 0; font-size: 24px; } p { color: #66788a; line-height: 1.8; font-size: 14px; }
.indeterminate-track { height: 5px; background: #eaf0f5; overflow: hidden; margin: 24px 0; border-radius: 5px; }
.indeterminate-track span { display: block; width: 30%; height: 100%; background: #357b97; animation: progress 2s ease-in-out infinite alternate; }
@keyframes progress { from { transform: translateX(0); } to { transform: translateX(230%); } }
.milestone { display: flex; gap: 12px; align-items: center; color: #297753; }.milestone span { border-radius: 50%; padding: 4px 7px; background: #eaf7ef; }
ol { list-style: none; padding: 0; } li { display: flex; gap: 12px; align-items: center; padding: 12px 0; border-bottom: 1px solid #f0f3f6; font-size: 14px; }
li small { color: #7b8996; margin-left: auto; font-size: 11px; }.pending-dot { width: 9px; height: 9px; border: 1px solid #9eb2c1; border-radius: 50%; }
.step-index { display: grid; place-items: center; flex: 0 0 32px; height: 32px; border: 1px solid #c9dbe3; border-radius: 8px; color: #6c8a99; font-size: 11px; }.step-copy strong { display: block; font-weight: 550; color: #36576c; }.step-copy > span { display: block; margin-top: 5px; font-size: 11px; color: #788e9b; }.progress-note { font-size: 12px; } @media (prefers-reduced-motion: reduce) { .indeterminate-track span { animation: none; } }
@media (max-width: 600px) { .analysis-progress { padding: 20px; } li { flex-wrap: wrap; } li small { width: 100%; margin-left: 21px; } }
</style>
