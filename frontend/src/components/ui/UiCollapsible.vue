<script setup lang="ts">
// UiCollapsible: STUB (T-08). Built in T-17 by fe2 (plan 40 section 4.2, wave 1b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-17 is done.
// Reka: https://reka-ui.com/docs/components/collapsible
//   parts: Collapsible
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/
// Keyboard: Enter or Space on the trigger opens and closes.
defineOptions({ name: 'UiCollapsible' })
</script>

<template>
  <slot />
</template>
