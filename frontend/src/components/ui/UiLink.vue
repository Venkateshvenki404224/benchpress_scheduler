<script setup lang="ts">
// UiLink: STUB (T-08). Built in T-10 by sdev (plan 40 section 4.2, wave 0a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-10 is done.
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/link/
// Keyboard: Enter follows the link.
defineOptions({ name: 'UiLink' })
</script>

<template>
  <slot />
</template>
