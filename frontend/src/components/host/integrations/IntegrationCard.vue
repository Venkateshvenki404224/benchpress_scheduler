<script setup lang="ts">
// One provider card: title, parts, state badge, the line under it, then the page's body slot and actions.
import { computed } from 'vue'
import { __ } from '@/i18n'
import { badgeOf, lineOf, PART_LABEL, PROVIDER_NAME, type Card } from './state'

const props = defineProps<{ card: Card; isAdmin: boolean; badgeOverride?: { label: string; tone: string }; lineOverride?: string }>()
const badge = computed(() => props.badgeOverride || badgeOf(props.card.state))
const line = computed(() => props.lineOverride ?? lineOf(props.card, props.isAdmin))
const name = computed(() => PROVIDER_NAME[props.card.provider] || props.card.provider)
const TONE: Record<string, string> = {
  neutral: '',
  success: 'bg-bc-success-bg text-bc-success-ink',
  warning: 'bg-bc-warning-bg text-bc-warning-ink',
  danger: 'bg-bc-danger-bg text-bc-danger-ink',
}
</script>

<template>
  <section class="panel" :aria-labelledby="'ic-' + card.provider + (card.scope || '')" :data-testid="'card-' + card.provider" :data-state="card.state">
    <div class="panel-header flex-wrap gap-2">
      <div class="min-w-0">
        <h2 :id="'ic-' + card.provider + (card.scope || '')" class="panel-title">{{ name }}</h2>
        <p v-if="card.parts.length" class="text-xs text-ink-muted" data-testid="card-parts">{{ card.parts.map((p) => __(PART_LABEL[p] || p)).join(', ') }}</p>
      </div>
      <span class="badge" :class="TONE[badge.tone] || ''" data-testid="card-badge">{{ badge.label }}</span>
    </div>
    <div class="panel-body grid gap-4">
      <p v-if="line" class="text-sm text-ink-muted" data-testid="card-line">{{ line }}</p>
      <slot />
      <div v-if="$slots.actions" class="flex flex-wrap items-center gap-2"><slot name="actions" /></div>
    </div>
  </section>
</template>
