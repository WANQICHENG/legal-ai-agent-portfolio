<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { getReviewTypes } from '@/api/review-types'
import type { ProductReviewMode, ProductReviewSelection, ReviewType } from '@/types/review-types'

defineProps<{ disabled?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [value: ProductReviewSelection | null] }>()
const types = ref<ReviewType[]>([])
const typeId = ref('saas_contract_review')
const mode = ref<ProductReviewMode>('comprehensive')
const focus = ref<string[]>([])
const pending = ref(false)
const error = ref(false)
const selected = computed(() => types.value.find(item => item.review_type_id === typeId.value))
const selectedMode = computed(() => selected.value?.review_modes.find(item => item.id === mode.value))

async function load() {
  pending.value = true
  error.value = false
  try {
    types.value = await getReviewTypes()
    if (!types.value.length) throw new Error('Empty review catalog')
    if (!selected.value) typeId.value = types.value[0]!.review_type_id
  } catch {
    types.value = []
    error.value = true
  } finally {
    pending.value = false
  }
}
watch(typeId, () => { focus.value = []; mode.value = 'comprehensive' })
watch(mode, () => { focus.value = [] })
watch([selected, mode, focus, pending], () => {
  const valid = !pending.value && selectedMode.value?.enabled
    && selected.value?.available_review_modes.includes(mode.value)
    && (mode.value !== 'clause_focused' || focus.value.length > 0)
  emit('update:modelValue', valid ? {
    reviewTypeId: typeId.value, reviewMode: mode.value,
    focusDimensions: mode.value === 'clause_focused' ? [...focus.value] : [],
  } : null)
}, { deep: true, immediate: true })
onMounted(load)
</script>

<template>
  <section class="review-studio" aria-label="专业合同审查配置" :aria-busy="pending">
    <div class="studio-intro"><span>专业审查配置</span><h2>为这份合同，选择合适的审查。</h2><p>先选合同场景，再确定范围；甲乙方视角在下方综合审查中选择。</p></div>
    <p v-if="pending" role="status">正在加载专业审查类型…</p>
    <div v-else-if="error" class="catalog-error" role="alert">审查配置暂不可用。<el-button link type="primary" @click="load">重新加载</el-button></div>
    <template v-else>
      <fieldset :disabled="disabled" class="studio-fieldset">
        <legend><span class="step-number">01</span>选择审查类型 <small>明确合同场景</small></legend>
        <div class="type-grid">
          <label v-for="(item, index) in types" :key="item.review_type_id" class="type-card" :class="{ active: typeId === item.review_type_id }">
            <input v-model="typeId" type="radio" name="review-type" :value="item.review_type_id" />
            <span class="type-index">{{ ['SaaS', 'NDA', '服务协议'][index] ?? '合同' }}</span>
            <strong>{{ item.display_name }}</strong><span class="type-description">{{ item.description }}</span>
          </label>
        </div>
      </fieldset>
      <fieldset :disabled="disabled" class="studio-fieldset">
        <legend><span class="step-number">02</span>选择审查模式 <small>确定审查范围</small></legend>
        <div class="mode-grid">
          <label v-for="item in selected?.review_modes" :key="item.id" class="mode-card" :class="{ active: mode === item.id, unavailable: !item.enabled }">
            <input v-model="mode" type="radio" name="product-review-mode" :value="item.id" :disabled="!item.enabled" />
            <strong>{{ item.display_name }}</strong><small v-if="!item.enabled">仅规划 · 暂不可选</small>
          </label>
        </div>
        <p class="mode-explanation">{{ selectedMode?.description }}</p>
      </fieldset>
      <fieldset v-if="mode === 'clause_focused'" :disabled="disabled" class="studio-fieldset focus-fieldset">
        <legend>重点关注的条款 <small>至少选择一项</small></legend>
        <div class="dimension-grid">
          <label v-for="item in selected?.review_dimensions" :key="item.id"><input v-model="focus" type="checkbox" :value="item.id" />{{ item.label }}</label>
        </div>
      </fieldset>
      <div class="studio-summary"><span>审查范围</span><strong>{{ selected?.display_name }} / {{ selectedMode?.display_name }}</strong><small v-if="mode === 'clause_focused'">已选 {{ focus.length }} 项</small></div>
    </template>
  </section>
</template>

<style scoped>
.review-studio { color: #1e344d; margin-bottom: 24px; }
.studio-intro { padding: 22px 24px; margin-bottom: 26px; background: linear-gradient(120deg, #eef5fa, #f6f8f5); border-radius: 12px; border-left: 3px solid #285d78; }
.studio-intro > span { font-size: 10px; font-weight: 700; letter-spacing: .18em; color: #527589; }
.studio-intro h2 { font-size: 21px; margin: 8px 0; line-height: 1.5; }
.studio-intro p { color: #64788a; font-size: 13px; margin: 0; }
.studio-fieldset { border: 0; padding: 0; margin: 0 0 24px; min-width: 0; }
.studio-fieldset legend > small { margin-left: 8px; font-size: 10px; color: #728b99; font-weight: 400; }
.studio-fieldset legend { font-size: 14px; font-weight: 700; padding: 0; margin-bottom: 14px; }
.step-number { color: #7895a5; margin-right: 10px; font-size: 12px; }
.type-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.type-card { position: relative; display: flex; flex-direction: column; gap: 12px; padding: 17px 14px; border: 1px solid #dce4eb; border-radius: 10px; cursor: pointer; background: #fff; transition: border-color .15s, background .15s; }
.type-card input { position: absolute; top: 17px; right: 12px; }
.type-index { font-size: 11px; letter-spacing: .1em; color: #627f92; }
.type-card strong { font-size: 14px; line-height: 1.6; }
.type-description { font-size: 12px; line-height: 1.8; color: #617487; }
.active { border-color: #2f6d8a !important; background: #f1f7fb !important; }
.type-card:focus-within, .mode-card:focus-within { outline: 2px solid #427d9a; outline-offset: 2px; }
input { accent-color: #286782; }
.mode-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.mode-card { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; padding: 13px 12px; border: 1px solid #dce4eb; border-radius: 8px; cursor: pointer; font-size: 13px; }
.mode-card small { font-size: 10px; font-weight: 400; }
.unavailable { color: #8996a2; background: #f7f8f9; cursor: not-allowed; }
.mode-explanation { color: #667b8f; font-size: 12px; line-height: 1.8; margin-bottom: 0; }
.dimension-grid { display: flex; flex-wrap: wrap; gap: 10px; }
.dimension-grid label { display: flex; gap: 7px; align-items: center; padding: 8px 10px; background: #f4f7fa; border-radius: 6px; font-size: 12px; cursor: pointer; }
.focus-fieldset small { font-weight: 400; color: #6d8091; }
.studio-summary { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; padding: 14px; background: #f6f8fa; border-radius: 8px; font-size: 12px; line-height: 1.7; }
.studio-summary > span { color: #6d8091; }
.catalog-error { padding: 16px; color: #a54737; background: #fff5f2; border-radius: 8px; }
fieldset:disabled { opacity: .6; }
@media (max-width: 700px) { .type-grid { grid-template-columns: 1fr; } .studio-intro { padding: 18px; } .studio-intro h2 { font-size: 18px; } }
</style>
