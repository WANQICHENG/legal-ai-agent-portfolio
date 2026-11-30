<script setup lang="ts">
import { followUpTopics } from '@/utils/followUpTopics'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { createTaskConversation, listTaskConversations, type ConversationSummary } from '@/api/conversations'
import { uiErrorMessage } from '@/utils/uiError'
const props = defineProps<{ taskId: string }>()
const router = useRouter()
const items = ref<ConversationSummary[]>([])
const creating = ref(false)
const loading = ref(false)
let selectedFinding: number | undefined
const error = ref('')
const entry = ref<HTMLElement>()
const suggestions = followUpTopics
async function load() {
  loading.value = true; error.value = ''
  try { items.value = await listTaskConversations(props.taskId) }
  catch (cause) { error.value = uiErrorMessage(cause, '暂时无法读取关联会话，请稍后重试。') }
  finally { loading.value = false }
}
function open(id: string, topic?: string) {
  void router.push({ name: 'conversation-detail', params: { id }, query: topic ? { topic, task: props.taskId } : { task: props.taskId } })
}
async function createAndOpen(index?: number) {
  if (creating.value || loading.value) return
  creating.value = true; error.value = ''
  try {
    const existing = await listTaskConversations(props.taskId)
    const result = existing[0] ?? await createTaskConversation(props.taskId)
    await router.push({ name: 'conversation-detail', params: { id: result.conversationId },
      query: { task: props.taskId, ...(index === undefined ? {} : { finding: String(index + 1), topic: 'risk' }) } })
  } catch (cause) { error.value = uiErrorMessage(cause, '当前 法律助手服务暂不可用，无法创建会话。请刷新列表后重试。') }
  finally { creating.value = false }
}
function openForFinding(index: number) {
  selectedFinding = index
  if (!loading.value && !error.value && items.value.length) {
    void router.push({ name: 'conversation-detail', params: { id: items.value[0]!.conversationId },
      query: { task: props.taskId, topic: 'risk', finding: String(index + 1) } })
    return
  }
  entry.value?.scrollIntoView({ block: 'center' })
  entry.value?.focus({ preventScroll: true })
}
defineExpose({ openForFinding })
onMounted(load)
</script>
<template>
  <section ref="entry" tabindex="-1" class="conversation-entry" aria-label="继续询问入口">
    <p class="conversation-eyebrow">合同法律助手</p><h2>继续询问，把问题带回合同。</h2><p>围绕这份合同继续提问。进入会话后可编辑并发送问题；打开页面或选择快捷问题不会运行分析。</p>
    <div class="topic-grid"><el-button v-for="item in suggestions" :key="item.id" :disabled="loading || !items.length" @click="open(items[0]!.conversationId, item.id)"><span><strong>{{ item.label }}</strong><small class="question-english">进入会话后确认发送</small></span></el-button></div>
    <div class="reference-shortcuts">
      <el-button link type="primary" :disabled="loading || !items.length" @click="open(items[0]!.conversationId, 'law')">查看相关法律依据</el-button>
      <el-button link type="primary" :disabled="loading || !items.length" @click="open(items[0]!.conversationId, 'party_a')">如果我是甲方应该怎么修改？</el-button>
    </div>
    <p v-if="loading" role="status">正在读取关联会话…</p>
    <div v-else-if="error" role="alert"><p>{{ error }}</p><el-button @click="load">重新读取</el-button></div>
    <el-empty v-else-if="!items.length" description="当前审查暂无关联会话。创建会话后可继续提问。" :image-size="64"><el-button type="primary" :loading="creating" @click="createAndOpen(selectedFinding)">创建会话并进入</el-button><p>仅创建会话，不会自动发送问题。</p></el-empty>
    <ul v-else><li v-for="(item, index) in items" :key="item.conversationId"><span>关联会话 {{ index + 1 }}</span><el-button link type="primary" @click="open(item.conversationId)">查看会话记录</el-button></li></ul>
    <small>最多展示最近 20 个已有会话。快捷问题只填充阅读主题；只有在会话中点击发送才会请求新的回答。</small>
  </section>
</template>
<style scoped>
.conversation-eyebrow { letter-spacing: .12em; font-size: 10px !important; color: #5a8293; margin: 0 0 10px; }.topic-grid strong { font-size: 12px; font-weight: 500; }.question-english { display: block; margin-top: 6px; font-size: 10px; color: #688491; }.topic-grid .el-button { text-align: left; }
.reference-shortcuts { display: flex; flex-wrap: wrap; gap: 8px 16px; margin-top: 14px; }.reference-shortcuts .el-button { margin-left: 0; white-space: normal; height: auto; line-height: 1.8; }
.conversation-entry { padding: 20px; margin-top: 24px; border: 1px solid #dbe6ef; border-radius: 12px; background: #f7fafc; } h2 { margin: 0 0 10px; font-size: 19px; } p { color: #647a8c; line-height: 1.8; font-size: 13px; }.topic-grid { display: flex; flex-wrap: wrap; gap: 8px; }.topic-grid .el-button { margin-left: 0; height: auto; white-space: normal; padding: 10px; } ul { padding: 0; list-style: none; } li { display: flex; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #e3ebf0; } small { color: #6b8091; line-height: 1.8; }
</style>
