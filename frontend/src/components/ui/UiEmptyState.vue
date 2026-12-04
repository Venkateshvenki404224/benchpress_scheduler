<script setup lang="ts">
// Vristo / Benchpress empty state (BP partials/empty_state.php): 48 px round icon tile in the tenant tint, bold
// title, a sentence, actions. `panel` (default) draws it as its own centred card (forbidden, no branch); set
// :panel="false" to put it inside an existing panel. Attributes land on the root.
withDefaults(defineProps<{ icon?: string; title?: string; panel?: boolean; tone?: 'primary' | 'neutral' | 'warning' | 'danger' }>(), {
  icon: 'lucide-inbox',
  panel: true,
  tone: 'primary',
})
const TILE: Record<string, string> = {
  primary: 'bg-primary-light text-primary-strong',
  neutral: 'bg-subtle text-ink-muted',
  warning: 'bg-bc-warning-bg text-bc-warning-ink',
  danger: 'bg-bc-danger-bg text-bc-danger-ink',
}
</script>

<template>
  <div :class="panel ? 'panel mx-auto mt-12 max-w-bc-phone p-8 text-center' : 'px-4 py-8 text-center'">
    <span class="mx-auto mb-4 flex size-12 items-center justify-center rounded-full" :class="TILE[tone]" aria-hidden="true">
      <span class="size-6" :class="icon"></span>
    </span>
    <component :is="panel ? 'h1' : 'h3'" v-if="title" class="text-lg font-bold text-ink">{{ title }}</component>
    <div class="mt-2 text-sm text-ink-muted"><slot /></div>
    <div v-if="$slots.actions" class="mt-6 flex flex-wrap items-center justify-center gap-3"><slot name="actions" /></div>
  </div>
</template>
