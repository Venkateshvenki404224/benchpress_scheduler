<script setup lang="ts">
// Header (56 px, Vristo: white panel, hairline bottom border, 36 px round icon buttons).
// lg+:      ≡ · tenant name · · date · Demo data · theme · role chip · user menu
// below lg: ≡ · mark · page name · · role chip (sm+) · user menu
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { __ } from '@/i18n'
import { roleLabel, session } from '@/stores/session'
import { orgName, theme, toggleTheme } from '@/stores/branding'
import { layout, sidebarState, toggleSidebar } from '@/stores/layout'
import BrandMark from './BrandMark.vue'
import UserMenu from './UserMenu.vue'

defineProps<{ today: string }>()
const route = useRoute()
const pageName = computed(() => (route.meta.title ? __(route.meta.title as string) : orgName()))
const toggleLabel = computed(() =>
  layout.lg ? (sidebarState.value === 'open' ? __('Collapse the sidebar') : __('Expand the sidebar')) : __('Open menu'),
)
</script>

<template>
  <header class="sticky top-0 z-bc-topbar flex h-bc-topbar items-center gap-2 border-b border-line bg-surface px-4 sm:gap-3 sm:px-6">
    <button
      type="button"
      class="header-btn"
      :aria-label="toggleLabel"
      :aria-expanded="layout.lg ? sidebarState === 'open' : sidebarState === 'drawer-open'"
      data-testid="sidebar-toggle"
      @click="toggleSidebar"
    >
      <span class="lucide-menu size-5" aria-hidden="true"></span>
    </button>

    <template v-if="!layout.lg">
      <BrandMark size="size-7" />
      <span class="flex min-w-0 flex-col leading-tight">
        <span class="truncate text-base font-bold">{{ pageName }}</span>
      </span>
    </template>
    <span v-else class="flex min-w-0 items-center gap-3">
      <span class="truncate text-base font-extrabold tracking-tight text-ink" data-testid="brand-name">{{ orgName() }}</span>
    </span>

    <span class="flex-1"></span>
    <span class="hidden text-xs font-semibold tabular-nums text-ink-faint xl:inline">{{ today }}</span>
    <span
      v-if="session.demoMode"
      class="status hidden border-bc-warning-line bg-bc-warning-bg text-bc-warning-ink sm:inline-flex"
      ><span class="lucide-flask-conical size-3.5" aria-hidden="true"></span>{{ __('Demo data') }}</span
    >
    <button
      v-if="layout.lg"
      type="button"
      class="header-btn"
      :aria-label="theme.dark ? __('Switch to light') : __('Switch to dark')"
      :title="theme.dark ? __('Switch to light') : __('Switch to dark')"
      data-testid="theme-toggle"
      @click="toggleTheme"
    >
      <span class="size-5" :class="theme.dark ? 'lucide-moon' : 'lucide-sun'" aria-hidden="true"></span>
    </button>
    <span class="badge hidden sm:inline-flex" data-testid="role-chip">{{ roleLabel() }}</span>
    <UserMenu :today="today" />
  </header>
</template>
