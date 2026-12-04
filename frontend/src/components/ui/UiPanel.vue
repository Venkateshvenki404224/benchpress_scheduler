<script setup lang="ts">
// Vristo panel / card (components.md §2-3): `panel` + optional `panel-header` (real h2 title), body, footer.
//   <UiPanel title="Vitals" aria-label="Vitals"> ... <template #actions><UiButton .../></template></UiPanel>
// Attributes (data-testid, aria-label, role) land on the root <section>. `flush` drops the body padding (tables).
withDefaults(
  defineProps<{ title?: string; subtitle?: string; step?: number | string; flush?: boolean; as?: string; headingLevel?: 2 | 3 }>(),
  { as: 'section', headingLevel: 2 },
)
</script>

<template>
  <component :is="as" class="panel">
    <div v-if="title || $slots.header || $slots.actions" class="panel-header">
      <slot name="header">
        <div class="flex min-w-0 items-center gap-2.5">
          <span v-if="step !== undefined" class="step" aria-hidden="true">{{ step }}</span>
          <component :is="'h' + headingLevel" class="panel-title truncate">{{ title }}</component>
          <span v-if="subtitle" class="truncate text-xs font-semibold text-ink-faint">{{ subtitle }}</span>
        </div>
      </slot>
      <div v-if="$slots.actions" class="flex shrink-0 items-center gap-2"><slot name="actions" /></div>
    </div>
    <div :class="flush ? '' : 'panel-body'"><slot /></div>
    <div v-if="$slots.footer" class="panel-footer"><slot name="footer" /></div>
  </component>
</template>
