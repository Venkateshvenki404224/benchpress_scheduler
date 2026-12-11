<script setup lang="ts">
// App shell (Vristo vertical layout): skip link, sidebar (open / rail / drawer), header, offline banner,
// <main id="main">. Used for every host route; guest routes are `meta.bare` and skip it.
import { onMounted, onUnmounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import { closeDrawer, sidebarState } from '@/stores/layout'
import { session } from '@/stores/session'
import OfflineBanner from '@/components/common/OfflineBanner.vue'
import AppSidebar from './AppSidebar.vue'
import AppHeader from './AppHeader.vue'

const route = useRoute()
// The date in the host's own zone when they have a profile, else the browser's; in the viewer's locale (plan 40 §8
// rule 11: `undefined` is the browser's language, as lib/when.ts uses).
function formatToday(): string {
  const opts: Intl.DateTimeFormatOptions = { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }
  try {
    return new Intl.DateTimeFormat(undefined, { ...opts, timeZone: session.host?.timezone || undefined }).format(new Date())
  } catch {
    return new Intl.DateTimeFormat(undefined, opts).format(new Date())
  }
}
const today = formatToday()

// The drawer closes on navigation and on Esc. In rail mode a clicked nav link would keep focus, and :focus-within
// would keep the rail widened over the page after the new screen opens: drop that focus.
watch(
  () => route.fullPath,
  () => {
    closeDrawer()
    const a = document.activeElement as HTMLElement | null
    if (a && a.closest('aside.bc-aside')) a.blur()
    // The pointer may still rest on the rail after a click: keep it collapsed until the pointer leaves (D-15).
    const aside = document.querySelector('aside.bc-aside') as HTMLElement | null
    if (aside && sidebarState.value === 'rail' && aside.matches(':hover')) {
      aside.classList.add('bc-held')
      aside.addEventListener('mouseleave', () => aside.classList.remove('bc-held'), { once: true })
    }
  },
)
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && sidebarState.value === 'drawer-open') closeDrawer()
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div class="bc-shell min-h-screen" :data-sidebar="sidebarState">
    <a href="#main" class="bc-skip">{{ __('Skip to content') }}</a>
    <div
      v-if="sidebarState === 'drawer-open'"
      class="fixed inset-0 z-bc-overlay bg-backdrop/60 lg:hidden"
      aria-hidden="true"
      @click="closeDrawer"
    ></div>
    <AppSidebar />
    <div class="bc-main flex min-h-screen flex-col">
      <AppHeader :today="today" />
      <OfflineBanner />
      <main id="main" tabindex="-1" class="mx-auto w-full max-w-bc-content flex-1 px-4 py-5 focus:outline-none sm:px-6">
        <slot />
      </main>
    </div>
  </div>
</template>
