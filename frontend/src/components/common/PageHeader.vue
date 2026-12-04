<script setup lang="ts">
// Page header (design/shell.md §5; R-05 BP partials/page_header.php): h1 + a faint subtitle on the same baseline,
// actions on the right. No list markup (the lab beat reads main -> first listitem).
// RR1-06: the ONE page head of every screen, so the h1 sits at the same y everywhere: a 44 px row (the tallest
// action, a large search, fits in it) pulled up 4 px into main's top padding. `back` draws the house-style xs
// breadcrumb (chevron, text-ink-faint, hover primary) ABOVE the h1, out of flow in that padding, so a page with a
// way back keeps the same h1 y and the same fold as one without. `back.to` = a link; without it the button emits
// `back` (the page runs its own guard, e.g. lab entry's unsaved check). `back.testid` keeps the page's test id.
import type { RouteLocationRaw } from 'vue-router'

export interface PageBack {
  label: string
  to?: RouteLocationRaw
  title?: string
  testid?: string
}

defineProps<{ title: string; subtitle?: string; back?: PageBack }>()
const emit = defineEmits<{ back: [] }>()
const BACK_CLASS =
  'absolute -top-3 left-0 inline-flex max-w-full items-center gap-0.5 rounded-sm text-xs font-semibold leading-4 text-ink-faint hover:text-primary focus-visible:shadow-bc-focus focus-visible:outline-none'
</script>

<template>
  <div class="relative -mt-1 mb-4 flex min-h-11 flex-wrap items-center justify-between gap-x-4 gap-y-2" data-c="PageHeader">
    <template v-if="back">
      <RouterLink v-if="back.to" :to="back.to" :title="back.title" :class="BACK_CLASS" :data-testid="back.testid"
        ><span class="lucide-chevron-left size-3.5 shrink-0" aria-hidden="true"></span><span class="truncate">{{ back.label }}</span></RouterLink
      >
      <button v-else type="button" :title="back.title" :class="BACK_CLASS" :data-testid="back.testid" @click="emit('back')">
        <span class="lucide-chevron-left size-3.5 shrink-0" aria-hidden="true"></span><span class="truncate">{{ back.label }}</span>
      </button>
    </template>
    <div class="flex min-w-0 max-w-full flex-[1_0_auto] flex-wrap items-baseline gap-x-3 gap-y-0.5">
      <h1 class="text-bc-heading text-ink">{{ title }}</h1>
      <p v-if="subtitle" class="text-sm font-semibold text-ink-faint">{{ subtitle }}</p>
      <slot name="title-extra" />
    </div>
    <div v-if="$slots.actions" class="flex items-center gap-2"><slot name="actions" /></div>
  </div>
  <slot />
</template>
