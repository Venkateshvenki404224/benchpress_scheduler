<script setup lang="ts">
// UiToggleGroup: STUB (T-08). Built in T-17 by fe2 (plan 40 section 4.2, wave 1b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-17 is done.
// Reka: https://reka-ui.com/docs/components/toggle-group
//   parts: ToggleGroup
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/button/
// Keyboard: Arrows move between items; Enter or Space toggles; Tab leaves the group.
defineOptions({ name: 'UiToggleGroup' })
</script>

<template>
  <slot />
</template>
