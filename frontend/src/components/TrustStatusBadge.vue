<script setup lang="ts">
// Pure presentation of a supplied field. No scoring, checkmark or inferred trust.
defineProps<{ label: string; value?: string | null }>()
</script>
<template>
  <span class="trust-status"><span>{{ label }}：</span><strong>{{ value || '未提供' }}</strong></span>
</template>
<style scoped>
.trust-status { display: inline-flex; flex-wrap: wrap; gap: 0; align-items: baseline; border: 1px solid #dbe4eb; border-radius: 7px; padding: 7px 10px; background: #f5f8fa; color: #5d7385; font-size: 12px; line-height: 1.7; overflow-wrap: anywhere; max-width: 100%; box-sizing: border-box; }.trust-status strong { font-weight: 600; color: #3c566a; }
</style>
