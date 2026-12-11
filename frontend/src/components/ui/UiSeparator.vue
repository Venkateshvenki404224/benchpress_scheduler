<script setup lang="ts">
// UiSeparator: STUB (T-08). Built in T-15 by sdev (plan 40 section 4.2, wave 1a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-15 is done.
// Reka: https://reka-ui.com/docs/components/separator
//   parts: Separator
// APG: none (a static separator is not focusable)
// Keyboard: None.
defineOptions({ name: 'UiSeparator' })
</script>

<template>
  <slot />
</template>
