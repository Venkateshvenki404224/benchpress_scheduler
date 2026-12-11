<script setup lang="ts">
// UiForm: STUB (T-08). Built in T-11 by fe1 (plan 40 section 4.2, wave 0b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-11 is done.
// Reka: https://reka-ui.com/docs/components/form
//   parts: Form (FormRoot)
// APG: none (native form; https://www.w3.org/WAI/tutorials/forms/)
// Keyboard: Enter in a single-line field submits; after a failed submit focus moves to the first field with an error.
defineOptions({ name: 'UiForm' })
</script>

<template>
  <slot />
</template>
