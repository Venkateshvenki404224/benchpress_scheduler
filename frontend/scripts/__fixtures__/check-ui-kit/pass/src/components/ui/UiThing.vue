<script setup lang="ts">
// UiThing: a fixture wrapper.
// Reka: https://reka-ui.com/docs/components/switch
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/switch/
// Keyboard: Space toggles.
import { SwitchRoot, SwitchThumb } from 'reka-ui'
defineProps<{ variant?: string }>()
</script>

<template>
  <SwitchRoot><SwitchThumb /></SwitchRoot>
</template>
