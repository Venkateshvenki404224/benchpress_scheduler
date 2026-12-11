<script setup lang="ts">
// UiListbox: STUB (T-08). Built in T-17 by fe2 (plan 40 section 4.2, wave 1b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-17 is done.
// Reka: https://reka-ui.com/docs/components/listbox
//   parts: Listbox
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/listbox/
// Keyboard: Up and Down move; Home and End jump; typing jumps to a match; Enter or Space selects.
defineOptions({ name: 'UiListbox' })
</script>

<template>
  <slot />
</template>
