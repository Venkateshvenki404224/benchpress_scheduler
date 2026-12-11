<script setup lang="ts">
// UiNumberField: STUB (T-08). Built in T-13 by sdev (plan 40 section 4.2, wave 2); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-13 is done.
// Reka: https://reka-ui.com/docs/components/number-field
//   parts: NumberField
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/spinbutton/
// Keyboard: Up and Down step; Page Up and Page Down take a large step; Home and End go to the minimum and maximum.
defineOptions({ name: 'UiNumberField' })
</script>

<template>
  <slot />
</template>
