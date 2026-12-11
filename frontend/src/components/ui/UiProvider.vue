<script setup lang="ts">
// UiProvider: STUB (T-08). Built in T-10 by sdev (plan 40 section 4.2, wave 0a); until then it only renders its
// default slot, so an early import compiles. Do not use it in a screen before build-log.md says T-10 is done.
// Reka: https://reka-ui.com/docs/utilities/config-provider
//   parts: ConfigProvider
// APG: none (configuration: renders no control)
// Keyboard: None of its own. Sets dir, locale and translated built-in labels for every Reka part below it; in an embed it keeps popups inside the guest root.
defineOptions({ name: 'UiProvider' })
</script>

<template>
  <slot />
</template>
