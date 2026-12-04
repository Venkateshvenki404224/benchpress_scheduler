<script setup lang="ts">
// User menu: name and `username · role · Demo data · date`; Theme Light (default) / Dark / System as menuitemradio;
// Open Desk (System Managers only); Log out (POST logout, clear sessionStorage, load /login).
import { computed, onMounted } from 'vue'
import { __ } from '@/i18n'
import { UiMenu } from '@/components/ui'
import type { UiMenuGroup } from '@/components/ui'
import { initials, isSystemManager, logout, roleLabel, session } from '@/stores/session'
import { setTheme, theme } from '@/stores/branding'
import { apps, loadApps } from '@/stores/apps'
import { promptInstall, pwa } from '@/stores/pwa'

const props = defineProps<{ today: string }>()

const username = computed(() => session.user.split('@')[0])
const shortName = computed(() => (session.fullName.length > 20 ? session.fullName.slice(0, 19) + '…' : session.fullName))
const userInitials = computed(() => initials(session.fullName))

onMounted(loadApps)

// "Apps" (the Desk apps list, permission-filtered by the server), then Desk for people who may open it, then
// "Install app" while the browser offers it. A user with only Scheduler and nothing else sees none of this.
const appGroup = computed<UiMenuGroup[]>(() => {
  const items: UiMenuGroup['items'] = apps.list.map((a) => ({
    key: 'app-' + a.name,
    testid: 'app-' + a.name,
    label: a.title,
    image: a.logo,
    icon: 'lucide-layout-grid',
    hint: a.name === 'benchpress_scheduler' ? __('(this app)') : undefined,
    onSelect: () => window.location.assign(a.route),
  }))
  const desk = isSystemManager()
  if (items.length < 2 && !desk) return []
  if (desk) items.push({ key: 'desk', label: __('Open Desk'), icon: 'lucide-square-terminal', onSelect: () => (window.location.href = '/desk') })
  return [{ label: __('Apps'), items }]
})
const installGroup = computed<UiMenuGroup[]>(() =>
  pwa.canInstall && !pwa.standalone
    ? [{ items: [{ key: 'install', testid: 'install-app', label: __('Install app'), icon: 'lucide-download', onSelect: () => promptInstall() }] }]
    : [],
)

const groups = computed<UiMenuGroup[]>(() => [
  {
    label: __('Theme'),
    radio: true,
    items: [
      { key: 'light', label: __('Light'), hint: __('(default)'), icon: 'lucide-sun', checked: theme.mode === 'light', onSelect: () => setTheme('light') },
      { key: 'dark', label: __('Dark'), icon: 'lucide-moon', checked: theme.mode === 'dark', onSelect: () => setTheme('dark') },
      { key: 'system', label: __('System'), icon: 'lucide-monitor', checked: theme.mode === 'system', onSelect: () => setTheme('system') },
    ],
  },
  ...appGroup.value,
  ...installGroup.value,
  { items: [{ key: 'logout', label: __('Log out'), icon: 'lucide-log-out', onSelect: () => logout() }] },
])
</script>

<template>
  <UiMenu :groups="groups" align="end" content-class="w-64" :aria-label="__('User menu')">
    <template #trigger="{ open }">
      <button
        type="button"
        aria-haspopup="menu"
        :aria-expanded="open"
        :title="session.fullName"
        class="flex min-h-bc-touch shrink-0 items-center gap-2 rounded-full py-1 pl-1 pr-1 hover:bg-subtle sm:min-h-0 sm:pr-2"
        data-testid="user-menu"
      >
        <span class="avatar flex size-9 text-sm" aria-hidden="true">
          <img v-if="session.image" :src="session.image" alt="" class="size-full object-cover" />
          <template v-else>{{ userInitials }}</template>
        </span>
        <span class="hidden max-w-[11rem] truncate text-sm font-semibold sm:block">{{ shortName }}</span>
        <span class="lucide-chevron-down hidden size-4 text-ink-faint sm:inline-block" aria-hidden="true"></span>
        <span class="sr-only sm:hidden">{{ __('User menu') }}</span>
      </button>
    </template>
    <template #header>
      <div class="px-4 pb-2 pt-1">
        <div class="truncate text-sm font-bold">{{ session.fullName }}</div>
        <div class="text-xs text-ink-faint">
          {{ username }} · {{ roleLabel() }}<template v-if="session.demoMode"> · {{ __('Demo data') }}</template> · {{ props.today }}
        </div>
      </div>
    </template>
  </UiMenu>
</template>
