<script setup lang="ts">
// App shell (44-ux-spec.md section 2.1): skip link, sidebar (1024 px and wider) or the navigation drawer (below),
// header, offline banner, <main id="main">. Used for every host route; guest routes are `meta.bare` and skip it.
// The drawer (NavDrawer, a UiDrawer) is loaded only below 1024 px, so the guest shell's closure stays small.
// Nothing here animates a width: the drawer slides by transform (--dur-long, none under reduced motion).
import { defineAsyncComponent, watch } from 'vue'
import { useRoute } from 'vue-router'
import { __ } from '@/i18n'
import { closeNav, layout } from '@/stores/layout'
import { tour } from '@/stores/tour'
import { UiLink } from '@/components/ui'
import OfflineBanner from '@/components/common/OfflineBanner.vue'
import AppSidebar from './AppSidebar.vue'
import AppHeader from './AppHeader.vue'

const NavDrawer = defineAsyncComponent(() => import('./NavDrawer.vue'))
// The Settings dialog (lib/settings.ts), loaded only while the address asks for it (`?settings=`).
const SettingsDialog = defineAsyncComponent(() => import('./SettingsDialog.vue'))
// The product tour (stores/tour.ts), loaded only while one runs.
const TourRunner = defineAsyncComponent(() => import('@/components/tour/TourRunner.vue'))

const route = useRoute()
watch(() => route.fullPath, closeNav)
</script>

<template>
  <div class="min-h-screen bg-paper text-ink">
    <UiLink
      href="#main"
      class="sr-only focus:not-sr-only focus:fixed focus:start-2 focus:top-2 focus:z-tooltip focus:rounded-control focus:bg-paper-2 focus:px-3 focus:py-2 focus:shadow-2"
      data-testid="skip-link"
      >{{ __('Skip to content') }}</UiLink
    >
    <AppSidebar v-if="layout.lg" />
    <NavDrawer v-else />
    <SettingsDialog v-if="route.query.settings !== undefined" />
    <TourRunner v-if="tour.id" />
    <div class="flex min-h-screen flex-col lg:ps-60">
      <AppHeader />
      <OfflineBanner />
      <main id="main" tabindex="-1" class="w-full flex-1 px-4 pb-12 pt-6 focus:outline-none md:px-6 lg:px-8">
        <div class="w-full max-w-[75rem]">
          <slot />
        </div>
      </main>
    </div>
  </div>
</template>
