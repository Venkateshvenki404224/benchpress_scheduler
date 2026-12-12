<script setup lang="ts">
// The page header of every host screen (44-ux-spec.md section 2.1): the h1 at text-xl, weight 600; under it one
// line of subtitle in ink-2; page actions at the inline end of the same row, wrapping under the title below 640 px;
// 24 px to the first block. `back` draws a small way back above the h1: `back.to` is a link; without it the button
// emits `back` (the page runs its own guard, e.g. the editor's unsaved check). `back.testid` keeps the page's test id;
// `subtitleTestid` puts a test id on the subtitle line (Bookings: zone-note).
import type { RouteLocationRaw } from 'vue-router'
import { UiButton, UiLink } from '@/components/ui'

export interface PageBack {
  label: string
  to?: RouteLocationRaw
  title?: string
  testid?: string
}

defineProps<{ title: string; subtitle?: string; subtitleTestid?: string; back?: PageBack }>()
const emit = defineEmits<{ back: [] }>()
</script>

<template>
  <div class="mb-6" data-c="PageHeader">
    <template v-if="back">
      <UiLink
        v-if="back.to"
        :to="back.to"
        plain
        tone="muted"
        standalone
        class="mb-1 gap-1 text-sm font-medium hover:text-ink"
        :title="back.title"
        :data-testid="back.testid"
        ><span class="lucide-chevron-left size-4 shrink-0 rtl:rotate-180" aria-hidden="true"></span><span class="truncate">{{ back.label }}</span></UiLink
      >
      <UiButton
        v-else
        variant="quiet"
        size="sm"
        icon="lucide-chevron-left"
        class="-ms-3 mb-1"
        :label="back.label"
        :title="back.title"
        :data-testid="back.testid"
        @click="emit('back')"
      />
    </template>
    <div class="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
      <div class="min-w-0 flex-[1_1_20rem]">
        <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 class="text-xl font-semibold text-ink">{{ title }}</h1>
          <slot name="title-extra" />
        </div>
        <p v-if="subtitle" class="mt-1 text-sm text-ink-2" :data-testid="subtitleTestid">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.actions" class="flex flex-wrap items-center gap-2"><slot name="actions" /></div>
    </div>
  </div>
  <slot />
</template>
