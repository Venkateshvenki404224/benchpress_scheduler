<script setup lang="ts">
// The screens list, shared by the sidebar (1024 px and wider) and the navigation drawer (44-ux-spec.md section 2.1).
// Every destination shows an icon and a text label. The current one has the sunk fill, ink text, weight 600 and
// aria-current="page", so it is never shown by colour alone. Admin-only screens sit in the "Workspace admin" group,
// which is not rendered for a host. `navigate` fires on every pick, so the drawer can close even on the current page.
import { computed, useId } from 'vue'
import { useRoute } from 'vue-router'
import { isAdmin, session } from '@/stores/session'
import { navGroups } from '@/lib/nav'
import { UiLink } from '@/components/ui'

defineEmits<{ navigate: [] }>()

const route = useRoute()
const groups = computed(() => navGroups(isAdmin(), !!session.host))
const active = computed(() => route.meta.section as string | undefined)
const adminHeading = useId()

const ITEM =
  'flex min-h-9 items-center gap-3 rounded-control px-3 text-sm font-medium hover:bg-sunk aria-[current=page]:bg-sunk aria-[current=page]:font-semibold aria-[current=page]:text-ink [@media(pointer:coarse)]:min-h-11'
</script>

<template>
  <nav :aria-label="__('Screens')">
    <ul class="flex flex-col gap-0.5">
      <li v-for="s in groups.main" :key="s.section">
        <UiLink
          :to="s.path"
          plain
          tone="muted"
          :class="ITEM"
          :aria-current="active === s.section ? 'page' : undefined"
          :data-testid="'nav-' + s.section"
          @click="$emit('navigate')"
        >
          <span class="size-[18px] shrink-0" :class="s.icon" aria-hidden="true"></span>
          <span class="min-w-0 truncate">{{ __(s.label) }}</span>
        </UiLink>
      </li>
    </ul>
    <div v-if="groups.admin.length" class="mt-6" data-testid="nav-group-admin">
      <p :id="adminHeading" class="px-3 pb-1.5 text-xs font-medium text-ink-2">{{ __('Workspace admin') }}</p>
      <ul class="flex flex-col gap-0.5" :aria-labelledby="adminHeading">
        <li v-for="s in groups.admin" :key="s.section">
          <UiLink
            :to="s.path"
            plain
            tone="muted"
            :class="ITEM"
            :aria-current="active === s.section ? 'page' : undefined"
            :data-testid="'nav-' + s.section"
            @click="$emit('navigate')"
          >
            <span class="size-[18px] shrink-0" :class="s.icon" aria-hidden="true"></span>
            <span class="min-w-0 truncate">{{ __(s.label) }}</span>
          </UiLink>
        </li>
      </ul>
    </div>
  </nav>
</template>
