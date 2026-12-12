<script setup lang="ts">
// Header (44-ux-spec.md section 2.1): 56 px, sticky at the top of the content column, paper-2 ground, a hairline at
// the bottom. The page title (h1) belongs to the page, not here.
//   1024 px and wider: at the inline end, the "Demo data" badge (demo sites), the theme button, the user menu.
//   below 1024 px: the menu button (opens the navigation drawer), the tenant mark, the page name; the user menu at
//   the inline end. The badge and the theme choice live in the user menu there.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { __ } from '@/i18n'
import { session } from '@/stores/session'
import { orgName, theme, toggleTheme } from '@/stores/branding'
import { layout, openNav } from '@/stores/layout'
import { UiBadge, UiButton } from '@/components/ui'
import BrandMark from './BrandMark.vue'
import UserMenu from './UserMenu.vue'

const route = useRoute()
const pageName = computed(() => (route.meta.title ? __(route.meta.title as string) : orgName()))
const themeLabel = computed(() => (theme.dark ? __('Switch to light') : __('Switch to dark')))
</script>

<template>
  <header class="sticky top-0 z-sticky flex h-14 shrink-0 items-center gap-2 border-b border-line bg-paper-2 px-2 md:px-4 lg:px-8">
    <template v-if="!layout.lg">
      <UiButton
        variant="quiet"
        size="touch"
        icon="lucide-menu"
        :aria-label="__('Open menu')"
        aria-haspopup="dialog"
        :aria-expanded="layout.navOpen"
        data-testid="sidebar-toggle"
        @click="openNav"
      />
      <BrandMark size="size-7" />
      <span class="min-w-0 flex-1 truncate text-md font-semibold text-ink">{{ pageName }}</span>
    </template>
    <span v-else class="flex-1"></span>
    <template v-if="layout.lg">
      <UiBadge v-if="session.demoMode" tone="warning" icon="lucide-flask-conical" :label="__('Demo data')" data-testid="demo-badge" />
      <UiButton
        variant="quiet"
        :icon="theme.dark ? 'lucide-moon' : 'lucide-sun'"
        :aria-label="themeLabel"
        data-testid="theme-toggle"
        @click="toggleTheme"
      />
    </template>
    <UserMenu />
  </header>
</template>
