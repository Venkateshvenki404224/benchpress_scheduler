<script setup lang="ts">
// Teams list (plan 4.1, T-31): every team the user may read, with member count; a 403 shows "Not allowed".
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiBadge, UiPanel } from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'

interface TeamRow { name: string; title: string; slug: string; member_count: number; is_active?: number; can_manage?: boolean }
const rows = ref<TeamRow[]>([])
const loading = ref(true)
const error = ref<any>(null)
const forbidden = computed(() => error.value?.status === 403)

async function load() {
  loading.value = true
  error.value = null
  try {
    const r = await api.get<TeamRow[]>('host.list_teams', {})
    rows.value = Array.isArray(r) ? r : []
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <PageHeader :title="__('Teams')" :subtitle="__('Team members and how bookings are shared')" />
  <StateMessage v-if="loading" state="loading" :rows="3" />
  <StateMessage v-else-if="forbidden" state="empty" :message="__('Not allowed: you are not a member of any team.')" />
  <StateMessage v-else-if="error" state="error" :error="error" @retry="load" />
  <StateMessage v-else-if="!rows.length" state="empty" :message="__('No teams yet. An administrator creates teams.')" data-testid="teams-empty" />
  <div v-else class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" data-testid="teams-list">
    <RouterLink v-for="t in rows" :key="t.name" :to="'/teams/' + encodeURIComponent(t.name)" class="block rounded-md focus-visible:shadow-bc-focus focus-visible:outline-none" :data-testid="'team-' + t.name">
      <UiPanel :title="t.title" :subtitle="t.slug">
        <div class="flex items-center gap-2 text-sm text-ink-muted">
          <span class="lucide-users size-4" aria-hidden="true"></span>
          {{ plural(t.member_count, '{0} member', '{0} members') }}
          <UiBadge v-if="t.is_active === 0" tone="warning">{{ __('Off') }}</UiBadge>
          <UiBadge v-if="t.can_manage" tone="soft-primary">{{ __('Manager') }}</UiBadge>
        </div>
      </UiPanel>
    </RouterLink>
  </div>
</template>
