<script setup lang="ts">
// UiAlertDialog: STUB (T-08). Built in T-10 by sdev (plan 40 section 4.2, wave 0a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-10 is done.
// Reka: https://reka-ui.com/docs/components/alert-dialog
//   parts: AlertDialog
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/
// Keyboard: Focus starts on the safe (cancel) button; Tab stays inside; Escape cancels; focus returns to the opener.
defineOptions({ name: 'UiAlertDialog' })
</script>

<template>
  <slot />
</template>
