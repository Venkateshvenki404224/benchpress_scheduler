<script setup lang="ts">
// UiDrawer: STUB (T-08). Built in T-10 by sdev (plan 40 section 4.2, wave 0a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-10 is done.
// Reka: https://reka-ui.com/docs/components/dialog
//   parts: Dialog (side left, right or bottom; plan D-10)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
// Keyboard: As UiDialog: focus trapped, Escape closes, focus returns to the opener.
defineOptions({ name: 'UiDrawer' })
</script>

<template>
  <slot />
</template>
