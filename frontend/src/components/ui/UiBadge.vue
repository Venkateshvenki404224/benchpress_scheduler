<script setup lang="ts">
// UiBadge: a short status or category word in a row (Confirmed, Off, Manager, Demo data). Always words; the tone
// only repeats them, so nothing is told by colour alone.
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (as span; `as` or `asChild` change the element)
// APG: none (not interactive: a piece of text)
//   WAI: https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html (always a text label)
// Keyboard: None.
//
//   <UiBadge :tone="statusTone(b.status)" :label="__(b.status)" data-testid="drawer-status" />
//   <UiBadge tone="warning" icon="lucide-flask-conical">{{ __('Demo data') }}</UiBadge>
//
// tone: neutral (default, sunk ground) | success | warning | danger (the status tints with their text colour) | info
//   (neutral ground, ink text) | primary, soft-primary, teal (the tenant's soft tint, used for roles such as Manager,
//   never for a status) | outline-primary (an edge, no fill). Legacy tones map: attention -> warning, critical ->
//   danger, blocked -> neutral. Props kept: tone, icon (a lucide class), label (or the default slot), plus as and
//   asChild. Attributes (data-testid, class) land on the badge.
import { computed } from 'vue'
import { Primitive, type AsTag } from 'reka-ui'
import type { Component } from 'vue'

defineOptions({ name: 'UiBadge' })

const props = withDefaults(defineProps<{ tone?: string; icon?: string; label?: string; as?: AsTag | Component; asChild?: boolean }>(), {
  tone: 'neutral',
  icon: undefined,
  label: undefined,
  as: 'span',
  asChild: false,
})

type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'accent' | 'outline'
const ALIAS: Record<string, Tone> = {
  neutral: 'neutral',
  blocked: 'neutral',
  info: 'info',
  success: 'success',
  ok: 'success',
  warning: 'warning',
  warn: 'warning',
  attention: 'warning',
  danger: 'danger',
  critical: 'danger',
  primary: 'accent',
  'soft-primary': 'accent',
  teal: 'accent',
  'outline-primary': 'outline',
}
const TONE: Record<Tone, string> = {
  neutral: 'border-transparent bg-sunk text-ink-2',
  info: 'border-line bg-paper-2 text-ink',
  success: 'border-transparent bg-ok-soft text-ok',
  warning: 'border-transparent bg-warn-soft text-warn',
  danger: 'border-transparent bg-danger-soft text-danger',
  accent: 'border-transparent bg-accent-soft text-accent-strong',
  outline: 'border-edge bg-transparent text-accent-text',
}
const tone = computed<Tone>(() => ALIAS[props.tone] ?? 'neutral')
</script>

<template>
  <Primitive
    :as="as"
    :as-child="asChild"
    class="inline-flex max-w-full items-center gap-1 whitespace-nowrap rounded-control border px-2 py-0.5 text-xs font-medium leading-4 tabular-nums"
    :class="TONE[tone]"
    :data-tone="tone"
  >
    <span v-if="icon" class="size-3.5 shrink-0" :class="icon" aria-hidden="true"></span>
    <slot>{{ label }}</slot>
  </Primitive>
</template>
