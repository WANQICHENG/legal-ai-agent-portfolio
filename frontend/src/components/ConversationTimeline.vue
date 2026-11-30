<script setup lang="ts">
import { computed } from 'vue'
import type { ConversationTurn } from '@/api/conversations'
import LegalRiskReportPanel from '@/components/LegalRiskReportPanel.vue'
import { assistantReport, systemEventLabel } from '@/utils/conversationPresentation'
import FollowUpMessage from '@/components/FollowUpMessage.vue'
import { parseFollowUpAnswer } from '@/utils/followUpAnswer'
import type { ContractEvidence } from '@/types/api'
const props = defineProps<{ turns: ConversationTurn[]; pending?: string; sending: boolean; evidenceActionMessage?: (evidence: ContractEvidence) => string }>()
const emit = defineEmits<{ viewSource: [evidence: ContractEvidence] }>()
const renderedTurns = computed(() => props.turns.map(turn => ({ ...turn, answer: turn.role === 'ASSISTANT' ? parseFollowUpAnswer(turn.message) : null, report: assistantReport(turn) })))
</script>
<template>
  <div class="message-list" aria-label="会话消息">
    <p v-if="!turns.length && !pending" class="conversation-empty">你可以围绕当前合同继续提问。选择下方问题或输入自己的问题；只有点击发送才会提交。</p>
    <article v-for="turn in renderedTurns" :key="turn.turnId" :class="['message-card', turn.role === 'USER' ? 'user-turn' : turn.role === 'SYSTEM_EVENT' ? 'system-turn' : 'assistant-turn']" :data-turn-role="turn.role" :data-turn-id="turn.turnId">
      <template v-if="turn.role === 'SYSTEM_EVENT'"><small>系统通知</small><p>{{ systemEventLabel(turn.message) }}</p></template>
      <template v-else-if="turn.role === 'USER'"><header>你 <small>{{ turn.status === 'RUNNING' ? '处理中' : turn.status === 'FAILED' ? '本轮未完成' : '已记录' }}</small></header><p class="message-text">{{ turn.message }}</p></template>
      <template v-else-if="turn.role === 'ASSISTANT'"><header>法律助手 <small>合同问题回复</small></header><FollowUpMessage v-if="turn.answer" :answer="turn.answer" :evidence-action-message="evidenceActionMessage" @view-source="emit('viewSource', $event)" /><details v-else-if="turn.report" class="legacy-answer"><summary>历史合同审查报告</summary><LegalRiskReportPanel :report="turn.report" :selected-evidence-key="null" :evidence-action-message="() => '请查看原风险依据。'" /></details><p v-else>当前记录未提供可展示的完整结构化回复。请查看原风险依据。</p></template>
      <p v-else>会话状态已更新</p>
    </article>
    <article v-if="pending" class="message-card user-turn pending-turn"><header>你 <small>正在提交</small></header><p class="message-text">{{ pending }}</p></article>
    <div v-if="sending" class="assistant-loading" role="status"><strong>法律助手正在分析…</strong><p>正在处理当前合同问题，结果返回前请勿重复发送。</p></div>
  </div>
</template>
<style scoped>
.message-list { display: grid; gap: 20px; padding: 20px; min-width: 0; }.message-card { min-width: 0; border: 1px solid #dce6ec; border-radius: 12px; padding: 18px; background: #fff; overflow-wrap: anywhere; }.message-card header { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 12px; font-size: 13px; color: #2d536b; margin-bottom: 12px; font-weight: 650; }.message-card small { font-size: 11px; color: #708695; font-weight: 400; }.message-text { white-space: pre-wrap; margin: 0; line-height: 1.9; font-size: 14px; }.user-turn { margin-left: clamp(20px, 12%, 140px); background: #eaf3f7; border-color: #cbdde7; }.assistant-turn { margin-right: 20px; }.system-turn { text-align: center; border: 0; border-radius: 6px; padding: 8px 12px; background: #eef1f3; font-size: 12px; color: #6b7d89; justify-self: center; }.system-turn p { margin: 4px 0; }.conversation-empty { padding: 28px; border: 1px dashed #cbdde5; border-radius: 12px; color: #6a8391; line-height: 1.9; }.assistant-loading { padding: 18px; color: #53798c; border-left: 3px solid #759bac; background: #f1f6f8; font-size: 13px; }.assistant-loading p { margin-bottom: 0; font-size: 12px; line-height: 1.8; }.message-card :deep(.citation-header strong), .message-card :deep(.legal-source-origin) { overflow-wrap: anywhere; min-width: 0; }
.message-list { gap: 22px; padding: 20px 16px; }.assistant-turn { margin-right: 0; border: 0; box-shadow: 0 4px 18px #45477506; padding: 20px; }
.message-card header { color: #5d5794; font-size: 14px; }.message-card small { font-size: 12px; }.message-text { font-size: 16px; }
.user-turn { border-radius: 18px 18px 4px 18px; background: #eeedfc; border-color: #e5e1f5; }.legacy-answer summary { font-size: 14px; cursor: pointer; color: #73788e; }
</style>
