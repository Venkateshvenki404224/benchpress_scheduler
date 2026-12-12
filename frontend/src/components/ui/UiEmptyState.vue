<script setup lang="ts">
// UiEmptyState: what is empty, why it matters, and one action (ux spec 44 section 6.0). `panel` (default) draws it as
// its own centred block for a whole screen; :panel="false" puts it inside an existing panel (never a card in a card).
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (as div)
// APG: none (not interactive; its action is a UiButton or UiLink in the `actions` slot)
//   WAI: https://www.w3.org/WAI/WCAG22/Understanding/info-and-relationships.html
// Keyboard: None of its own.
//
//   <UiEmptyState icon="lucide-calendar-plus" :title="__('Create your first event type')" data-testid="et-empty">
//     {{ __('An event type is a meeting people can book: its length, where it happens and when you are free.') }}
//     <template #actions><UiButton variant="primary" :label="__('New event type')" /></template>
//   </UiEmptyState>
//
// Props kept: icon (a lucide class, decorative), title (h1 in panel mode, h3 inside a panel), panel (true), tone
//   (neutral and primary: a quiet sunk disc; warning and danger: their status tint). Slots: default (the line),
//   actions. Attributes (data-testid, class) land on the root.
import { Primitive } from 'reka-ui'

defineOptions({ name: 'UiEmptyState' })

withDefaults(defineProps<{ icon?: string; title?: string; panel?: boolean; tone?: 'primary' | 'neutral' | 'warning' | 'danger' }>(), {
  icon: 'lucide-inbox',
  title: undefined,
  panel: true,
  tone: 'primary',
})
const TILE: Record<string, string> = {
  primary: 'bg-sunk text-ink-2',
  neutral: 'bg-sunk text-ink-2',
  warning: 'bg-warn-soft text-warn',
  danger: 'bg-danger-soft text-danger',
}
</script>

<template>
  <Primitive
    as="div"
    class="flex flex-col items-center text-center"
    :class="panel ? 'mx-auto mt-12 w-full max-w-md rounded-surface border border-line bg-paper-2 px-6 py-10' : 'px-4 py-8'"
  >
    <span v-if="icon" class="mb-4 flex size-12 items-center justify-center rounded-full" :class="TILE[tone] || TILE.neutral" aria-hidden="true">
      <span class="size-6" :class="icon"></span>
    </span>
    <component :is="panel ? 'h1' : 'h3'" v-if="title" class="font-semibold text-ink" :class="panel ? 'text-lg' : 'text-md'">{{ title }}</component>
    <div v-if="$slots.default" class="mt-2 max-w-prose text-sm text-ink-2"><slot /></div>
    <div v-if="$slots.actions" class="mt-6 flex flex-wrap items-center justify-center gap-3"><slot name="actions" /></div>
  </Primitive>
</template>
