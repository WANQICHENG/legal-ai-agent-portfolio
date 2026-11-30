<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { decideApproval, getApproval, type Approval, type ApprovalDecision } from '@/api/approvals'
import { approvalActionLabel, approvalDate, approvalError, approvalStatusLabels } from '@/utils/approvalPresentation'
const props = defineProps<{ approvalId: string | null; conversationId: string }>()
const emit = defineEmits<{ changed: []; busy: [value: boolean]; continue: [] }>()
const approval = ref<Approval>()
const loading = ref(false), submitting = ref(false), uncertain = ref(false)
const error = ref(''), comment = ref('')
let generation = 0
const canDecide = computed(() => approval.value?.status === 'PENDING' && !loading.value && !submitting.value && !uncertain.value && !error.value && comment.value.length <= 500)
async function load() {
  if (!props.approvalId || submitting.value || loading.value) return
  const current = generation
  loading.value = true; error.value = ''; approval.value = undefined
  try {
    const result = await getApproval(props.approvalId, props.conversationId)
    if (current !== generation) return
    approval.value = result; uncertain.value = false
  } catch (cause) { if (current === generation) error.value = approvalError(cause) }
  finally { if (current === generation) loading.value = false }
}
async function decide(decision: ApprovalDecision) {
  if (!canDecide.value || !props.approvalId) return
  const current = generation
  submitting.value = true; emit('busy', true); error.value = ''
  try {
    const result = await decideApproval(props.approvalId, props.conversationId, decision, comment.value)
    if (current !== generation) return
    approval.value = result; comment.value = ''; emit('changed')
  } catch (cause) {
    if (current !== generation) return
    error.value = approvalError(cause); uncertain.value = true; approval.value = undefined
  } finally { if (current === generation) { submitting.value = false; emit('busy', false) } }
}
watch(() => [props.approvalId, props.conversationId], () => {
  generation++; approval.value = undefined; comment.value = ''; error.value = ''; uncertain.value = false
  submitting.value = false; loading.value = false; void load()
}, { immediate: true })
onBeforeUnmount(() => { generation++ })
</script>
<template>
  <section class="human-review" aria-label="人工审核面板">
    <div class="review-intro"><span>人工审核</span><h2>{{ approval?.status === 'PENDING' ? '等待人工确认' : '人工审核' }}</h2><p>请核对建议与请求操作，再决定是否允许继续。</p></div>
    <p class="trust-boundary">人工批准不等于法律结论正确，也不改变证据或引用的验证状态。</p>
    <p v-if="!approvalId" class="review-note">当前记录未提供可读取的审批引用。请关闭面板并刷新会话；不会创建替代审核。</p>
    <p v-else-if="loading" role="status">正在读取审核内容…</p>
    <div v-if="error" class="review-error" role="alert">{{ error }}<p v-if="uncertain">备注已保留；请先确认服务端状态，避免重复决定。</p></div>
    <template v-if="approval">
      <div class="status-line" :data-approval-status="approval.status"><span>人工审核</span><strong>{{ approvalStatusLabels[approval.status] }}</strong></div>
      <dl><div><dt>请求操作</dt><dd>{{ approvalActionLabel(approval.requestedAction) }}</dd></div><div><dt>申请时间</dt><dd>{{ approvalDate(approval.createdAt) }}</dd></div><div><dt>到期时间</dt><dd>{{ approvalDate(approval.expiresAt) }}</dd></div><div v-if="approval.decidedAt"><dt>处理时间</dt><dd>{{ approvalDate(approval.decidedAt) }}</dd></div></dl><details v-if="approval.findingId" class="approval-technical"><summary>技术详情</summary><p>关联风险记录编号：{{ approval.findingId }}</p></details>
      <p v-if="approval.status === 'APPROVED'" class="result-note" role="status">审核已批准。批准本身不会启动分析；您发送下一条问题后，系统将按审核状态处理后续分析。</p>
      <p v-else-if="approval.status === 'REJECTED'" class="result-note" role="status">审核已拒绝，该操作不会继续执行。后续会话以服务端状态为准。</p>
      <p v-else-if="approval.status === 'EXPIRED'" class="result-note" role="status">本次审核已过期，未执行批准或继续分析。</p>
      <p v-else-if="approval.status === 'CANCELLED'" class="result-note" role="status">审核已取消，不提供继续操作。</p>
    </template>
    <div v-if="approval?.status === 'PENDING' || uncertain" class="comment-field"><label for="approval-comment">审核备注（可选）</label><textarea id="approval-comment" v-model="comment" maxlength="500" rows="2" :disabled="submitting" placeholder="仅用于人工审核记录，请勿填写敏感信息。" /><small>{{ comment.length }} / 500 · 仅用于审批记录，不进入 AI 上下文。</small></div>
    <div class="review-actions"><el-button v-if="approvalId" :disabled="loading || submitting" @click="load">刷新审核状态</el-button><span /><el-button v-if="approval?.status === 'PENDING'" type="danger" plain :disabled="!canDecide" @click="decide('REJECT')">拒绝建议</el-button><el-button v-if="approval?.status === 'PENDING'" type="primary" :disabled="!canDecide" :loading="submitting" @click="decide('APPROVE')">确认建议</el-button><el-button v-if="approval?.status === 'APPROVED'" type="primary" @click="emit('continue')">返回会话继续提问</el-button></div>
    <p v-if="submitting" role="status">正在提交人工决定，请勿重复操作…</p>
  </section>
</template>
<style scoped>
.human-review { color: #344c5b; font-size: 13px; line-height: 1.6; overflow-wrap: anywhere; }.review-intro { border-left: 3px solid #b69352; padding-left: 14px; }.review-intro span { color: #967645; font-size: 10px; letter-spacing: .14em; }.review-intro h2 { font-size: 22px; margin: 4px 0; }.review-intro p { margin: 0; color: #657c8a; }.trust-boundary { background: #f8f3e9; color: #846b41; padding: 10px 12px; border-radius: 8px; font-size: 12px; }.status-line { display: flex; justify-content: space-between; gap: 12px; padding: 12px; background: #f0f5f8; border-radius: 8px; }.status-line[data-approval-status="PENDING"] { background: #fff3db; color: #896123; }.status-line[data-approval-status="APPROVED"] { background: #eaf3ef; color: #466d5b; }.status-line[data-approval-status="REJECTED"] { background: #f8ece8; color: #986a58; }dl { margin: 12px 0; }dl div { display: grid; grid-template-columns: 110px minmax(0, 1fr); gap: 12px; padding: 6px 0; }dt { color: #788b97; }dd { margin: 0; }.comment-field { display: grid; gap: 6px; }.comment-field textarea { width: 100%; box-sizing: border-box; border: 1px solid #c9dae4; border-radius: 8px; padding: 9px; resize: vertical; max-height: 130px; color: #34566b; }.comment-field small { font-size: 11px; color: #748995; }.review-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }.review-actions span { flex: 1; }.review-actions .el-button { margin: 0; }.review-error { padding: 12px; background: #fff0eb; color: #975b46; border-radius: 8px; }.result-note, .review-note { color: #597386; }
.human-review { font-size: 14px; }.review-intro { border-left-color: #8b7acf; }.review-intro span { font-size: 12px; }.review-intro p { font-size: 16px; line-height: 1.8; }.comment-field small { font-size: 12px; }.approval-technical { color: #7b8197; font-size: 12px; margin: 12px 0; }.approval-technical summary { cursor: pointer; }
</style>
