<script setup lang="ts">
// UiDataState: STUB (T-08). Built in T-15 by sdev (plan 40 section 4.2, wave 1a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-15 is done.
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive
// APG: none (one region: loading, empty, error, forbidden, offline, ready; aria-busy while loading)
// Keyboard: None of its own; its actions are UiButton.
defineOptions({ name: 'UiDataState' })
</script>

<template>
  <slot />
</template>
