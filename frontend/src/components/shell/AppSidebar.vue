<script setup lang="ts">
// Vristo vertical sidebar: head (mark + short name, collapse), nav "Screens" (role-filtered real links, also in rail
// mode where the labels are clipped, not removed), footer "full name · role". White label: the tenant's name and
// mark come from the branding record.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { isAdmin, roleLabel, session } from '@/stores/session'
import { orgName, shortName } from '@/stores/branding'
import { collapseSidebar, layout, sidebarState } from '@/stores/layout'
import { NAV } from '@/lib/nav'
import BrandMark from './BrandMark.vue'

const route = useRoute()
const screens = computed(() => NAV.filter((n) => !n.admin || isAdmin()))
const active = computed(() => route.meta.section as string | undefined)
</script>

<template>
  <aside
    class="bc-aside fixed inset-y-0 left-0 z-bc-sidebar flex flex-col bg-surface shadow-bc-sidebar"
    :aria-label="__('Sidebar')"
    :inert="sidebarState === 'drawer' || undefined"
  >
    <div class="bc-aside-head flex h-bc-topbar shrink-0 items-center justify-between gap-2 px-4">
      <RouterLink to="/" class="flex min-w-0 items-center gap-2.5 rounded-md" :title="orgName()" :aria-label="__('{0} home', [orgName()])" data-testid="brand-home">
        <BrandMark size="size-8" />
        <span class="bc-label truncate text-xl font-extrabold tracking-tight text-ink">{{ shortName() }}</span>
      </RouterLink>
      <button
        type="button"
        class="bc-label header-btn size-8 bg-transparent"
        :aria-label="layout.lg ? __('Collapse the sidebar') : __('Close menu')"
        data-testid="sidebar-collapse"
        @click="collapseSidebar"
      >
        <span class="size-5" :class="layout.lg ? 'lucide-chevrons-left' : 'lucide-x'" aria-hidden="true"></span>
      </button>
    </div>
    <nav class="flex-1 overflow-y-auto overflow-x-hidden px-4 pb-4 pt-1" :aria-label="__('Screens')">
      <RouterLink
        v-for="s in screens"
        :key="s.section"
        :to="s.path"
        class="nav-link"
        :aria-current="active === s.section ? 'page' : undefined"
        :title="__(s.label)"
        :data-testid="'nav-' + s.section"
      >
        <span class="nav-icon" :class="s.icon" aria-hidden="true"></span><span class="bc-label">{{ __(s.label) }}</span>
      </RouterLink>
    </nav>
    <div class="bc-label border-t border-line px-5 py-3 text-xs text-ink-faint">{{ session.fullName }} · {{ roleLabel() }}</div>
  </aside>
</template>
