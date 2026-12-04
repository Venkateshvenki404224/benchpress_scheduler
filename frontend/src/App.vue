<script setup lang="ts">
// The toaster comes FIRST so toasts raised while a screen sets up are not dropped (vue-sonner only shows toasts
// published after it subscribed). Guest routes are `meta.bare`: no sidebar or header.
import { useRoute } from 'vue-router'
import AppShell from './components/shell/AppShell.vue'
import UiToaster from './components/ui/UiToaster.vue'

const route = useRoute()
</script>

<template>
  <UiToaster />
  <RouterView v-if="route.meta.bare" />
  <AppShell v-else>
    <RouterView />
  </AppShell>
</template>
