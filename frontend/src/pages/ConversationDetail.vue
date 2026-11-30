<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import AppShell from '@/components/AppShell.vue'
import ConversationTimeline from '@/components/ConversationTimeline.vue'
import HumanReviewPanel from '@/components/HumanReviewPanel.vue'
import { latestApprovalReference } from '@/utils/approvalPresentation'
import { getConversation, getConversationTurns, sendFollowUpMessage, type ConversationInfo, type ConversationTurn } from '@/api/conversations'
import { getTask } from '@/api/tasks'
import { getReviewOptions, listDocuments } from '@/api/documents'
import { parseReport } from '@/utils/legalReport'
import { followUpReadingTopics } from '@/utils/followUpTopics'
import { conversationAccessDenied, conversationError, conversationStatusLabels, followUpSuggestions, mergeConversationTurns, validMessage } from '@/utils/conversationPresentation'
import { riskLevelLabels, riskCategoryLabel } from '@/utils/riskPresentation'
import type { LegalRiskReport } from '@/types/api'
const props = defineProps<{ id: string }>()
const route = useRoute()
const conversation = ref<ConversationInfo>()
const turns = ref<ConversationTurn[]>([])
const loading = ref(false)
const sending = ref(false)
const uncertain = ref(false)
const error = ref('')
const draft = ref('')
const pending = ref<string>()
const historyElement = ref<HTMLElement>()
const input = ref<HTMLTextAreaElement>()
const filename = ref('合同名称未提供')
const skillLabel = ref('审查类型未提供')
const modeLabel = ref('审查视角未提供')
const originalReport = ref<LegalRiskReport | null>(null)
const approvalOpen = ref(false)
const approvalBusy = ref(false)
const approvalId = computed(() => latestApprovalReference(turns.value, props.id))
let generation = 0
const topic = computed(() => {
  const value = route.query.topic
  return typeof value === 'string' && Object.hasOwn(followUpReadingTopics, value) ? followUpReadingTopics[value] : undefined
})
const findingOrdinal = computed(() => {
  const value = route.query.finding
  if (typeof value !== 'string' || !/^[1-9]\d{0,4}$/.test(value)) return null
  if (typeof route.query.task === 'string' && route.query.task !== String(conversation.value?.taskId)) return null
  return Number(value)
})
const finding = computed(() => findingOrdinal.value ? originalReport.value?.issues[findingOrdinal.value - 1] : undefined)
const waitingApproval = computed(() => conversation.value?.status === 'WAITING_APPROVAL')
const runningTurn = computed(() => turns.value.some(turn => turn.status === 'RUNNING'))
const editable = computed(() => !!conversation.value?.documentId && conversation.value.status === 'ACTIVE'
  && !loading.value && !sending.value && !approvalBusy.value && !approvalOpen.value && !uncertain.value && !error.value && !runningTurn.value)
const canSend = computed(() => editable.value && validMessage(draft.value))
function fillQuestion(value: string) { if (sending.value) return; draft.value = value; input.value?.focus() }
async function scrollToLatest() { await nextTick(); const el = historyElement.value; if (el) el.scrollTop = el.scrollHeight }
async function scrollToReply(id: string) {
  await nextTick()
  const container = historyElement.value
  const reply = Array.from(container?.querySelectorAll<HTMLElement>('[data-turn-id]') ?? []).find(el => el.dataset.turnId === id)
  if (container && reply) container.scrollTop += reply.getBoundingClientRect().top - container.getBoundingClientRect().top
}
async function loadContext(info: ConversationInfo, current: number) {
  const [documents, options, task] = await Promise.allSettled([
    listDocuments(), getReviewOptions(), info.taskId ? getTask(String(info.taskId)) : Promise.resolve(null),
  ])
  if (current !== generation || conversation.value?.conversationId !== info.conversationId) return
  if (documents.status === 'fulfilled') filename.value = documents.value.find(item => item.id === info.documentId)?.filename ?? '合同名称未提供'
  if (options.status === 'fulfilled') {
    skillLabel.value = options.value.skills.find(item => item.id === info.skillId)?.label ?? '审查类型未提供'
    modeLabel.value = options.value.review_modes.find(item => item.id === info.reviewMode)?.label ?? '审查视角未提供'
  }
  if (task.status === 'fulfilled') originalReport.value = parseReport(task.value?.result)
}
async function refresh() {
  const current = generation, id = props.id
  loading.value = true; error.value = ''
  try {
    const [info, history] = await Promise.all([getConversation(id), getConversationTurns(id)])
    if (current !== generation) return
    conversation.value = info; turns.value = mergeConversationTurns([], history)
    uncertain.value = false
    void loadContext(info, current)
  } catch (cause) {
    if (current === generation) {
      error.value = conversationError(cause)
      if (conversationAccessDenied(cause)) {
        conversation.value = undefined; turns.value = []; originalReport.value = null
        filename.value = '合同名称未提供'; skillLabel.value = '审查类型未提供'; modeLabel.value = '审查视角未提供'
      }
    }
  }
  finally { if (current === generation) loading.value = false }
}
async function send() {
  if (!canSend.value) return
  const message = draft.value.trim(), current = generation, id = props.id
  sending.value = true; pending.value = message; error.value = ''
  void scrollToLatest()
  try {
    const result = await sendFollowUpMessage(id, message)
    if (current !== generation) return
    turns.value = mergeConversationTurns(turns.value, [result.userTurn, result.assistantTurn])
    pending.value = undefined; draft.value = ''
    await scrollToReply(result.assistantTurn.turnId)
    await refresh()
  } catch (cause) {
    if (current !== generation) return
    error.value = conversationError(cause); uncertain.value = true; pending.value = undefined
  } finally { if (current === generation) sending.value = false }
}
async function returnFromApproval() {
  approvalOpen.value = false
  await refresh()
  await nextTick()
  input.value?.focus()
}
watch(() => props.id, () => {
  generation++; conversation.value = undefined; turns.value = []; draft.value = ''; pending.value = undefined
  sending.value = false; uncertain.value = false; originalReport.value = null; approvalOpen.value = false; approvalBusy.value = false
  filename.value = '合同名称未提供'; skillLabel.value = '审查类型未提供'; modeLabel.value = '审查视角未提供'
  void refresh()
}, { immediate: true })
onBeforeUnmount(() => { generation++ })
</script>
<template>
  <AppShell><main class="conversation-page">
    <header class="conversation-heading">
      <div><p>围绕当前合同，继续深入了解</p><h1>合同法律助手</h1><small>关联会话记录 · {{ conversation ? (conversationStatusLabels[conversation.status] ?? '状态待确认') : '正在读取' }}</small></div>
      <div class="header-actions"><el-button v-if="approvalId && !waitingApproval" :disabled="sending || loading" @click="approvalOpen = true">查看人工审核</el-button><el-button :disabled="sending || loading || approvalBusy" @click="refresh">刷新记录</el-button><el-button @click="$router.push(conversation?.taskId ? `/tasks/${conversation.taskId}` : '/dashboard')">← 返回审查</el-button></div>
    </header>
    <section class="conversation-context" aria-label="当前讨论上下文">
      <p class="contract-context">{{ filename }} · {{ skillLabel }} · {{ modeLabel }}</p>
      <div v-if="finding" class="finding-context" data-testid="finding-context"><strong>当前讨论：{{ finding.clause }}</strong><span>{{ riskLevelLabels[finding.severity] }}</span><span>{{ riskCategoryLabel(finding.risk_category) }}</span></div>
      <small v-if="findingOrdinal">来自审查报告第 {{ findingOrdinal }} 项风险，仅用于定位原报告；后续分析以当前会话关联的合同与风险记录为准。</small>
      <small v-if="topic" class="reading-topic">阅读主题：{{ topic }}（尚未发送） <button type="button" :disabled="sending" @click="fillQuestion(topic!)">填入问题</button></small>
      <router-link v-if="conversation?.taskId" :to="`/tasks/${conversation.taskId}`">查看原风险依据 ↗</router-link>
    </section>
    <section ref="historyElement" class="history-scroll" aria-label="对话历史" tabindex="0">
      <p v-if="loading && !turns.length" class="loading-copy" role="status">正在加载会话记录…</p>
      <ConversationTimeline v-else :turns="turns" :pending="pending" :sending="sending" />
    </section>
    <section class="composer" aria-label="发送后续问题">
      <div v-if="waitingApproval" class="approval-notice" role="status"><strong>需要人工确认</strong> · 下一步操作需要人工审核。<el-button link type="primary" :disabled="sending || loading" @click="approvalOpen = true">查看人工审核</el-button></div>
      <p v-else-if="conversation?.status === 'ACTIVE' && !approvalId" class="composer-note">当前会话未返回人工审核请求。您可以继续提问。</p>
      <p v-else-if="conversation && conversation.status !== 'ACTIVE'" class="composer-note">当前会话不可发送新问题。</p>
      <p v-if="runningTurn && !sending" class="composer-note">上一轮仍在处理中，请刷新记录确认完成后再发送。</p>
      <div v-if="error" class="conversation-error" role="alert">{{ error }} <span v-if="uncertain">草稿已保留；请先点击“刷新记录”确认，系统不会自动重发。</span></div>
      <div class="suggestion-row" aria-label="推荐问题"><button v-for="question in followUpSuggestions" :key="question" type="button" :disabled="sending" @click="fillQuestion(question)">{{ question }}</button></div>
      <form @submit.prevent="send">
        <label class="sr-only" for="follow-up-message">输入法律问题</label>
        <textarea id="follow-up-message" ref="input" v-model="draft" rows="2" maxlength="8000" placeholder="输入法律问题…例如：请解释责任限制条款对甲方的影响。" :disabled="!editable" />
        <el-button native-type="submit" type="primary" :disabled="!canSend" :loading="sending">发送</el-button>
      </form>
      <p class="composer-note">{{ draft.length }} / 8000 · 推荐问题只填充输入框。点击发送将运行新的合同分析；回复仅辅助专业判断。</p>
    </section>
    <el-dialog v-model="approvalOpen" title="人工审核" width="min(600px, 90vw)" top="7vh" destroy-on-close :close-on-click-modal="!approvalBusy" :close-on-press-escape="!approvalBusy" :show-close="!approvalBusy"><HumanReviewPanel v-if="approvalOpen && conversation" :key="id" :approval-id="approvalId" :conversation-id="id" @busy="approvalBusy = $event" @changed="refresh" @continue="returnFromApproval" /></el-dialog>
  </main></AppShell>
</template>
<style scoped>
.conversation-page { display: grid; grid-template-rows: auto auto minmax(120px, 1fr) auto; height: calc(100dvh - 156px); min-height: 540px; max-width: 1100px; margin: auto; min-width: 0; }.conversation-heading { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 14px; }.conversation-heading p { font-size: 10px; letter-spacing: .12em; color: #668697; margin: 0 0 6px; }.conversation-heading h1 { font-size: 24px; margin-bottom: 5px; }.conversation-heading small { font-size: 11px; color: #6b8290; }.header-actions { display: flex; flex-wrap: wrap; gap: 8px; }.header-actions .el-button { margin: 0; }.conversation-context { display: grid; gap: 7px; padding: 12px 16px; border: 1px solid #dce6ec; background: #f0f6f8; border-radius: 10px 10px 0 0; font-size: 12px; overflow-wrap: anywhere; }.contract-context { margin: 0; color: #58758a; }.finding-context { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }.finding-context strong { color: #365b72; }.finding-context span { font-size: 10px; background: #e2ecf1; border-radius: 4px; padding: 3px 6px; }.conversation-context small { color: #7a8c97; font-size: 10px; }.conversation-context a, .reading-topic button { color: #3d718b; font-size: 11px; }.reading-topic button { border: 0; background: transparent; cursor: pointer; text-decoration: underline; }.history-scroll { overflow: auto; min-width: 0; min-height: 0; overscroll-behavior: contain; background: #f8fafb; border-inline: 1px solid #dce6ec; scroll-behavior: auto; }.composer { padding: 13px 16px 8px; border: 1px solid #dce6ec; border-radius: 0 0 10px 10px; background: #fff; }.suggestion-row { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }.suggestion-row button { padding: 6px 9px; font-size: 11px; color: #4c7188; border: 1px solid #d7e4eb; border-radius: 6px; background: #f6fafb; cursor: pointer; }.composer form { display: flex; align-items: flex-end; gap: 12px; }.composer textarea { flex: 1; min-width: 0; resize: none; border: 1px solid #cbdde7; border-radius: 8px; padding: 10px; line-height: 1.6; font-size: 13px; color: #254c63; }.composer textarea:focus { outline: 2px solid #86adbf; }.composer textarea:disabled { background: #f3f5f6; }.composer-note { font-size: 10px; color: #7b8d97; margin: 7px 0 0; line-height: 1.6; }.conversation-error { padding: 8px 10px; margin-bottom: 8px; background: #fff1ec; color: #995e46; font-size: 12px; line-height: 1.7; }.approval-notice { background: #fff5df; color: #8d6b34; padding: 8px; margin-bottom: 8px; font-size: 12px; }.loading-copy { padding: 24px; color: #6e8898; font-size: 13px; }.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 700px) { .conversation-page { height: auto; min-height: 75vh; }.history-scroll { max-height: 55vh; min-height: 160px; }.conversation-heading { flex-wrap: wrap; } }
</style>
