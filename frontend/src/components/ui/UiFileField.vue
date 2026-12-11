<script setup lang="ts">
// UiFileField: STUB (T-08). Built in T-13 by sdev (plan 40 section 4.2, wave 2); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-13 is done.
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive; a hidden native input type=file driven by a UiButton (exception b)
// APG: none (native file input)
// Keyboard: Enter or Space on the button opens the file picker.
defineOptions({ name: 'UiFileField' })
</script>

<template>
  <slot />
</template>
