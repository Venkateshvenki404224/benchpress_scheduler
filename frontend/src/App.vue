<script setup lang="ts">
// Root of both shells (host /scheduler and guest /book). UiProvider gives every Reka part the reading direction,
// the locale (boot.lang, else 'en') and translated built-in labels, and holds the toast manager; in an embed
// (/book/e/..., route meta.embed or boot.embed) it keeps popups inside the guest root. UiToaster draws the toasts;
// it loads in its own chunk after the first paint, and a toast raised before it mounts is kept (Reka's manager queues
// it) and shown when it does. Guest routes are `meta.bare`: no sidebar or header.
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import UiProvider from './components/ui/UiProvider.vue'
import { boot } from './boot'

const UiToaster = defineAsyncComponent(() => import('./components/ui/UiToaster.vue'))
// T-51 (fe2, logged in build-messages): the host shell loads in its own chunk. A static import put the shell, and
// through UserMenu -> lib/settingsLink.ts the host router (createWebHistory('/scheduler/')), into the entry chunk the
// guest pages share; the host router then rewrote every /book/... address to /book/scheduler/book/... (Page not found).
const AppShell = defineAsyncComponent(() => import('./components/shell/AppShell.vue'))
const route = useRoute()
const embed = computed(() => route.meta.embed === true || (boot.kind === 'guest' && boot.embed === true))
</script>

<template>
  <UiProvider :embed="embed">
    <UiToaster />
    <RouterView v-if="route.meta.bare" />
    <AppShell v-else>
      <RouterView />
    </AppShell>
  </UiProvider>
</template>
