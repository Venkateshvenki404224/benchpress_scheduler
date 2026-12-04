<script setup lang="ts">
// Vristo badge (rounded, text-xs semibold): neutral, primary, soft-primary, outline-primary, or a status tone
// (info, success, warning, danger, attention, teal). For a STATUS (word + tone + icon from statusOf) use
// StatusBadge / UiStatusPill instead: a status is never the brand colour.
import { computed } from 'vue'
import { toneClasses } from '@/design/tailwind.preset.js'

const props = withDefaults(defineProps<{ tone?: string; icon?: string; label?: string }>(), { tone: 'neutral' })
const cls = computed(() => {
  if (props.tone === 'primary') return 'badge-primary'
  if (props.tone === 'soft-primary') return 'badge-soft-primary'
  if (props.tone === 'outline-primary') return 'badge-outline-primary'
  if (props.tone === 'neutral') return ''
  const t = (toneClasses as Record<string, { pill: string }>)[props.tone]
  return t ? t.pill : ''
})
</script>

<template>
  <span class="badge" :class="cls">
    <span v-if="icon" class="size-3.5" :class="icon" aria-hidden="true"></span>
    <slot>{{ label }}</slot>
  </span>
</template>
