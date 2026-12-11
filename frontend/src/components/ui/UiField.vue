<script setup lang="ts">
// UiField: STUB (T-08). Built in T-11 by fe1 (plan 40 section 4.2, wave 0b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-11 is done.
// Reka: https://reka-ui.com/docs/components/field
//   parts: Field (FieldRoot, FieldLabel, FieldDescription, FieldError)
// APG: none (label, help and error tied with aria-describedby; https://www.w3.org/WAI/tutorials/forms/)
// Keyboard: None of its own; a click on the label focuses the control.
defineOptions({ name: 'UiField' })
</script>

<template>
  <slot />
</template>
