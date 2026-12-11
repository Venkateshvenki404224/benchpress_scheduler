<script setup lang="ts">
// UiStepper: STUB (T-08). Built in T-17 by fe2 (plan 40 section 4.2, wave 1b); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-17 is done.
// Reka: https://reka-ui.com/docs/components/stepper
//   parts: Stepper (vertical, non-linear; plan D-08)
// APG: none (a list of steps with states; each step's action is a UiLink or UiButton)
// Keyboard: Tab moves through each step's action; Enter follows it.
defineOptions({ name: 'UiStepper' })
</script>

<template>
  <slot />
</template>
