<script setup lang="ts">
// UiTextarea: STUB (T-08). Built in T-11 by fe1 (plan 40 section 4.2, wave 0b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-11 is done.
// Reka: https://reka-ui.com/docs/components/field
//   parts: Field (FieldControl as-child on the native textarea)
// APG: none (native textbox)
// Keyboard: Native text editing; Enter adds a line.
defineOptions({ name: 'UiTextarea' })
</script>

<template>
  <slot />
</template>
