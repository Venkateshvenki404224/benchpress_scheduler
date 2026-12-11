<script setup lang="ts">
// UiColorField: STUB (T-08). Built in T-13 by sdev (plan 40 section 4.2, wave 2); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-13 is done.
// Reka: https://reka-ui.com/docs/components/color-field
//   parts: ColorField and ColorSwatchPicker (Listbox-based)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/listbox/
// Keyboard: Arrows move between swatches and pick; Tab moves to the hex field, which takes #RRGGBB.
defineOptions({ name: 'UiColorField' })
</script>

<template>
  <slot />
</template>
