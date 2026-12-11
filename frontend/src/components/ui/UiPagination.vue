<script setup lang="ts">
// UiPagination: STUB (T-08). Built in T-13 by sdev (plan 40 section 4.2, wave 2); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-13 is done.
// Reka: https://reka-ui.com/docs/components/pagination
//   parts: Pagination
// APG: none (a nav landmark with aria-current on the page; https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/)
// Keyboard: Tab moves through the page buttons; Enter or Space goes to the page.
defineOptions({ name: 'UiPagination' })
</script>

<template>
  <slot />
</template>
