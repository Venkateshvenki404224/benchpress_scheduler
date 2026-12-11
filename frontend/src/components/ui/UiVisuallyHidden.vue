<script setup lang="ts">
// UiVisuallyHidden: STUB (T-08). Built in T-15 by sdev (plan 40 section 4.2, wave 1a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-15 is done.
// Reka: https://reka-ui.com/docs/utilities/visually-hidden
//   parts: VisuallyHidden
// APG: none (text for screen readers only)
// Keyboard: None.
defineOptions({ name: 'UiVisuallyHidden' })
</script>

<template>
  <slot />
</template>
