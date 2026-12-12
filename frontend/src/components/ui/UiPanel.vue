<script setup lang="ts">
// UiPanel: a bordered block of one screen (Weekly hours, Webhooks, Your links): paper-2 with a 1 px hairline and a
// 12 px radius, no shadow. An optional header holds a real heading, a subtitle and actions; an optional footer.
// Never put a UiPanel inside another (no card in a card).
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (as section by default; `as` changes the element)
// APG: none (not interactive; a region named by its heading when the page gives it aria-labelledby or aria-label)
//   WAI: https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/
// Keyboard: None of its own; the controls inside keep their own.
//
//   <UiPanel :title="__('Weekly hours')" :subtitle="__('Asia/Kolkata')" data-testid="weekly">
//     ...  <template #actions><UiButton :label="__('Copy')" /></template>
//   </UiPanel>
//
// Props kept: title (an h2, or h3 with headingLevel 3), subtitle, step (a small number before the title), flush (no
//   body padding, for tables and lists that run edge to edge), as ('section'), headingLevel (2), fill (the panel takes
//   its grid cell's full height and the body grows, so cards in one row line up; added 11 Dec 2026 for Integrations). Slots: default,
//   header (replaces the title block), actions, footer. Attributes (data-testid, aria-label, role) land on the root.
// data-ui="panel" on the root lets a container that is itself a card flatten it (the Settings dialog below 640 px).
import { Primitive, type AsTag } from 'reka-ui'
import type { Component } from 'vue'

defineOptions({ name: 'UiPanel' })

withDefaults(
  defineProps<{
    title?: string
    subtitle?: string
    step?: number | string
    flush?: boolean
    as?: AsTag | Component
    headingLevel?: 2 | 3
    fill?: boolean
  }>(),
  { title: undefined, subtitle: undefined, step: undefined, as: 'section', headingLevel: 2 },
)
</script>

<template>
  <Primitive :as="as" data-ui="panel" class="min-w-0 rounded-surface border border-line bg-paper-2 text-ink" :class="fill ? 'flex h-full flex-col' : ''">
    <div v-if="title || $slots.header || $slots.actions" class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-5 pt-4" :class="flush ? 'pb-3' : ''">
      <slot name="header">
        <div class="flex min-w-0 items-center gap-2.5">
          <span
            v-if="step !== undefined"
            class="inline-flex size-6 shrink-0 items-center justify-center rounded-full bg-sunk text-xs font-semibold tabular-nums text-ink-2"
            aria-hidden="true"
            >{{ step }}</span
          >
          <div class="flex min-w-0 flex-wrap items-baseline gap-x-2">
            <component :is="'h' + headingLevel" class="text-md font-semibold text-ink">{{ title }}</component>
            <span v-if="subtitle" class="text-sm text-ink-2">{{ subtitle }}</span>
          </div>
        </div>
      </slot>
      <div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-2"><slot name="actions" /></div>
    </div>
    <div :class="[flush ? '' : title || $slots.header || $slots.actions ? 'px-5 pb-5 pt-3' : 'p-5', fill ? 'flex flex-1 flex-col' : '']"><slot /></div>
    <div v-if="$slots.footer" class="flex flex-wrap items-center gap-2 border-t border-line px-5 py-3"><slot name="footer" /></div>
  </Primitive>
</template>
