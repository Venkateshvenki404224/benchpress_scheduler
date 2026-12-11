<script setup lang="ts">
// The frame of the Forbidden and Not found pages (44-ux-spec.md sections 6.14, 6.15): in the content column, at most
// 480 px, no panel. A decorative icon, the title (h1), one line, and "Go to Dashboard" as a secondary button link.
// `go-home` stays on that link; `homeTestid` (forbidden-home, not-found-home) is on the row that holds it, because
// one element carries one test id (plan 40 section 8.2 rule 4 keeps go-home). Sign out stays in the user menu.
import { UiButton } from '@/components/ui'

defineProps<{ icon: string; title: string; homeTestid?: string }>()
</script>

<template>
  <section class="max-w-[30rem] pt-10" aria-labelledby="notice-title">
    <span class="mb-5 flex size-10 items-center justify-center rounded-full bg-sunk text-ink-2" aria-hidden="true">
      <span class="size-5" :class="icon"></span>
    </span>
    <h1 id="notice-title" class="text-xl font-semibold text-ink">{{ title }}</h1>
    <div class="mt-2 text-md text-ink-2"><slot /></div>
    <div class="mt-6 flex" :data-testid="homeTestid">
      <UiButton to="/" variant="secondary" :label="__('Go to Dashboard')" data-testid="go-home" />
    </div>
  </section>
</template>
