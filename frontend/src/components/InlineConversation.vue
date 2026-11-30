<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ConversationTimeline from '@/components/ConversationTimeline.vue'
import HumanReviewPanel from '@/components/HumanReviewPanel.vue'
import { createTaskConversation, listTaskConversations, getConversation, getConversationTurns, sendFollowUpMessage, type ConversationInfo, type ConversationTurn } from '@/api/conversations'
import { conversationError, mergeConversationTurns, validMessage } from '@/utils/conversationPresentation'
import { parseFollowUpAnswer } from '@/utils/followUpAnswer'
import { latestApprovalReference } from '@/utils/approvalPresentation'
import { riskCategoryLabel, riskLevelLabels } from '@/utils/riskPresentation'
import type { ContractEvidence, LegalRiskIssue, LegalRiskLevel } from '@/types/api'
const props = defineProps<{ taskId: string; findingIndex?: number; finding?: LegalRiskIssue; evidenceActionMessage: (evidence: ContractEvidence) => string; canOpenOriginal?: boolean }>()
const emit = defineEmits<{ viewSource: [evidence: ContractEvidence]; busy: [value: boolean]; openOriginal: [] }>()
const conversation = ref<ConversationInfo>()
const turns = ref<ConversationTurn[]>([])
const loading = ref(false), sending = ref(false), uncertain = ref(false), error = ref(''), draft = ref(''), pending = ref<string>()
const approvalOpen = ref(false), approvalBusy = ref(false)
const history = ref<HTMLElement>(), input = ref<HTMLTextAreaElement>()
let disposed = false
const suggestions = ['为什么这个条款有风险？', '合同原文在哪里？', '中国法律依据是什么？', '如果我是甲方应该怎么改？', '给我一个修改后的条款示例']
const restored = computed(() => [...turns.value].reverse().map(t => t.role === 'ASSISTANT' ? parseFollowUpAnswer(t.message)?.discussion : null).find(Boolean))
const lastAnswer = computed(() => [...turns.value].reverse().find(t => t.role === 'ASSISTANT' && parseFollowUpAnswer(t.message)))
const canOfferRevision = computed(() => {
  const answer = lastAnswer.value ? parseFollowUpAnswer(lastAnswer.value.message) : null
  return !!answer && (props.findingIndex === undefined || answer.discussion?.finding_index === props.findingIndex)
})
const active = computed(() => props.finding ?? restored.value)
const approvalId = computed(() => conversation.value ? latestApprovalReference(turns.value, conversation.value.conversationId) : null)
const waiting = computed(() => conversation.value?.status === 'WAITING_APPROVAL')
const editable = computed(() => conversation.value?.status === 'ACTIVE' && !loading.value && !sending.value && !uncertain.value && !error.value && !approvalOpen.value && !approvalBusy.value && !turns.value.some(t => t.status === 'RUNNING'))
watch(sending, value => emit('busy', value))
async function scroll() { await nextTick(); if (history.value) history.value.scrollTop = history.value.scrollHeight }
function fill(value: string) { if (!editable.value) return; draft.value = value; input.value?.focus() }
async function refresh() {
  loading.value = true; error.value = ''
  try {
    const items = conversation.value ? null : await listTaskConversations(props.taskId)
    const id = conversation.value?.conversationId ?? items?.[0]?.conversationId ?? (await createTaskConversation(props.taskId)).conversationId
    const [info, messages] = await Promise.all([getConversation(id), getConversationTurns(id)])
    if (disposed) return
    conversation.value = info; turns.value = messages; uncertain.value = false
    await scroll()
  } catch (cause) { if (!disposed) error.value = conversationError(cause) }
  finally { if (!disposed) loading.value = false }
}
async function send() {
  if (!editable.value || !validMessage(draft.value) || !conversation.value) return
  const message = draft.value.trim(), id = conversation.value.conversationId
  sending.value = true; pending.value = message; error.value = ''; await scroll()
  try {
    const result = await sendFollowUpMessage(id, message, props.findingIndex)
    if (disposed) return
    turns.value = mergeConversationTurns(turns.value, [result.userTurn, result.assistantTurn])
    conversation.value = await getConversation(id)
    draft.value = ''; pending.value = undefined
    await scroll()
  } catch (cause) {
    if (!disposed) { error.value = conversationError(cause); uncertain.value = true }
  } finally { if (!disposed) { sending.value = false; pending.value = undefined } }
}
onMounted(refresh)
onBeforeUnmount(() => { disposed = true; emit('busy', false) })
</script>
<template>
  <section class="inline-chat" aria-label="合同智能问答" data-testid="inline-chat">
    <header class="inline-heading"><div><h2>合同智能问答</h2><p>基于当前合同、风险事项和已有依据继续提问。</p></div><el-button :disabled="loading || sending" @click="refresh">刷新记录</el-button></header>
    <section v-if="active" class="active-discussion" data-testid="active-discussion">
      <div class="discussion-label"><span>当前讨论</span><span>当前合同 + 当前风险事项</span></div>
      <strong>{{ active.clause }}</strong>
      <div class="discussion-meta"><span>风险等级：{{ riskLevelLabels[active.severity as LegalRiskLevel] || '待评估' }}</span><span>{{ riskCategoryLabel(active.risk_category) }}</span><el-button v-if="canOpenOriginal" link type="primary" @click="emit('openOriginal')">查看原合同</el-button></div>
    </section>
    <div ref="history" class="inline-history"><p v-if="loading" role="status">正在读取合同会话…</p><ConversationTimeline v-else :turns="turns" :pending="pending" :sending="sending" :evidence-action-message="evidenceActionMessage" @view-source="emit('viewSource', $event)" /></div>
    <section class="inline-composer">
      <div v-if="waiting" class="approval-state">等待人工确认。该操作需要人工审核。<el-button link type="primary" @click="approvalOpen = true">查看审核</el-button></div>
      <div v-if="error" role="alert" class="inline-error">{{ error }}<span v-if="uncertain"> 草稿已保留，请先刷新记录确认；不会自动重发。</span></div>
      <div v-if="canOfferRevision" class="revision-action"><div><strong>把讨论推进到修改方案</strong><small>基于当前条款继续追问，发送前可编辑。</small></div><el-button :disabled="!editable" @click="fill('给我一个可以直接替换的版本。请沿用当前讨论的条款与立场，明确区分建议文本和合同原文。')">生成修改版本</el-button></div>
      <div class="inline-suggestions"><button v-for="question in suggestions" :key="question" type="button" :disabled="!editable" @click="fill(question)">{{ question }}</button></div>
      <form @submit.prevent="send"><label class="input-label" for="inline-question">输入合同问题</label><textarea id="inline-question" ref="input" v-model="draft" :disabled="!editable" maxlength="8000" rows="3" placeholder="继续询问当前条款，或提出你的修改要求…" /><el-button native-type="submit" type="primary" :loading="sending" :disabled="!editable || !validMessage(draft)">发送</el-button></form>
      <small>推荐问题只填入输入框。建议文本不等于合同原文，使用前请专业复核。</small>
    </section>
    <el-dialog v-model="approvalOpen" title="人工审核" width="min(600px,90vw)" destroy-on-close :close-on-click-modal="!approvalBusy" :show-close="!approvalBusy" :close-on-press-escape="!approvalBusy"><HumanReviewPanel v-if="conversation && approvalOpen" :conversation-id="conversation.conversationId" :approval-id="approvalId" @busy="approvalBusy = $event" @changed="refresh" @continue="approvalOpen = false; refresh()" /></el-dialog>
  </section>
</template>
<style scoped>
.inline-chat { height: min(860px, calc(100dvh - 160px)); min-height: 590px; display: flex; flex-direction: column; border: 1px solid #e3e5f1; border-radius: 18px; background: #fff; overflow: hidden; }
.inline-heading { display: flex; justify-content: space-between; gap: 12px; padding: 18px 20px 12px; }h2 { font-size: 20px; margin: 0 0 6px; }.inline-heading p { margin: 0; color: #737c95; font-size: 14px; }
.active-discussion { display: grid; gap: 6px; margin: 0 18px 10px; padding: 12px 14px; background: #f1effc; border-radius: 12px; color: #615786; font-size: 14px; }.active-discussion span { font-size: 12px; }
.inline-history { flex: 1; min-height: 100px; overflow: auto; overscroll-behavior: contain; background: #fafbfe; }.inline-history > p { padding: 20px; color: #727c96; }
.inline-composer { padding: 12px 16px; border-top: 1px solid #ebedf5; }.inline-suggestions { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }.inline-suggestions button { border: 1px solid #e4e6f3; border-radius: 8px; color: #68708f; padding: 6px 9px; background: #fafaff; font-size: 12px; cursor: pointer; }
form { display: flex; align-items: flex-end; gap: 10px; }textarea { width: 100%; min-width: 0; border: 1px solid #d5d8ea; border-radius: 10px; resize: none; padding: 10px; font-size: 15px; line-height: 1.6; }textarea:focus { outline: 2px solid #9b94df; }small { display: block; color: #80879b; font-size: 12px; margin-top: 7px; }.input-label { position: absolute; clip: rect(0,0,0,0); width: 1px; height: 1px; overflow: hidden; }.inline-error { color: #985742; padding: 8px; font-size: 14px; background: #fff4ef; }.approval-state { color: #846728; padding: 8px; background: #fff8e5; }
.inline-chat { border-radius: 24px; box-shadow: 0 12px 40px #4e528009; }
.active-discussion { border: 1px solid #e5e0fa; border-radius: 14px; background: linear-gradient(115deg,#f1effe,#f5f8ff); padding: 14px 16px; }
.active-discussion strong { font-size: 16px; line-height: 1.6; }
.discussion-label, .discussion-meta { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 12px; }
.discussion-label { color: #737394; margin-bottom: 3px; }.discussion-meta { justify-content: flex-start; }
.revision-action { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 0 14px; }
.revision-action strong { font-size: 14px; font-weight: 600; color: #555777; }.revision-action small { margin-top: 4px; }
.inline-composer { background: #fff; }.inline-suggestions button:hover:enabled { background: #efedfc; border-color: #c9c2ec; }
.inline-suggestions button:focus-visible { outline: 2px solid #7464cd; outline-offset: 2px; }
</style>
