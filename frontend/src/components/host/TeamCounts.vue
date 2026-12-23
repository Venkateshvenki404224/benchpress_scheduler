<script setup lang="ts">
// Bookings, last 30 days (ux spec 44 section 6.7, plan 2.7, T-34; words of assignment rules 53-design-review §3): per
// host of the team, the bookings assigned on its round robin event types in the last 30 days. A UiTable of Host and
// Bookings (priority and weight are gone: assignment rules with Round Robin / Load Balancing replaced them, owner
// decision 12 Dec 2026, D-2 of docs/assignment-rules/40-plan.md). Nothing picks a host from these counts any more, so
// the line under the table (`team-rule`) says they are for reference only; an admin gets a link to Settings >
// Assignment rules, a host reads who sets them up (no admin named). Below 640 px each row keeps the name and the
// count on one line.
// Refetches on window focus and on "Refresh", so a new booking shows without a page reload. Its own states go
// through UiDataState (loading, empty "No hosts to count yet.", error with Try again, offline).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { UiButton, UiDataState, UiLink, UiPanel, UiSkeleton, UiTable, UiVisuallyHidden, stateOf } from '@/components/ui'
import { api } from '@/api'
import { settingsTo } from '@/lib/settingsLink'
import { isAdmin } from '@/stores/session'
import { __, plural, pageLocale } from '@/i18n'

export interface CountRow {
  host: string
  display_name: string
  confirmed?: number
  count?: number
}

const props = withDefaults(defineProps<{ team: string; days?: number }>(), { days: 30 })

const rows = ref<CountRow[] | null>(null)
const loading = ref(true)
const refreshing = ref(false)
const error = ref<unknown>(null)
let seq = 0

const admin = computed(() => isAdmin())
const title = computed(() => plural(props.days, __('Bookings, last {0} day'), __('Bookings, last {0} days')))
const state = computed(() => stateOf({ loading: loading.value, data: rows.value, error: error.value }))

async function load(quiet = false) {
  const mine = ++seq
  if (quiet) refreshing.value = true
  else loading.value = true
  error.value = null
  try {
    const r = await api.get<{ rows?: CountRow[] }>('host.get_team_counts', { name: props.team, days: props.days })
    if (mine !== seq) return
    rows.value = Array.isArray(r?.rows) ? r.rows : []
  } catch (e) {
    if (mine !== seq) return
    error.value = e
  } finally {
    if (mine === seq) loading.value = refreshing.value = false
  }
}

const nf = new Intl.NumberFormat(pageLocale())
const countOf = (r: CountRow) => Number(r.count ?? r.confirmed ?? 0)
const columns = computed(() => [
  { key: 'host', label: __('Host'), primary: true },
  { key: 'count', label: __('Bookings'), align: 'right' as const, num: true, action: true },
])
const onFocus = () => load(true)

onMounted(() => {
  load()
  window.addEventListener('focus', onFocus)
})
onBeforeUnmount(() => window.removeEventListener('focus', onFocus))
watch(
  () => props.team,
  () => load(),
)
defineExpose({ reload: () => load(true) })
</script>

<template>
  <UiPanel :title="title" data-testid="team-counts">
    <template #actions>
      <UiButton variant="quiet" size="sm" icon="lucide-refresh-cw" :loading="refreshing" :label="__('Refresh')" data-testid="team-counts-refresh" @click="load(true)" />
    </template>
    <UiDataState :state="state" :label="title" :heading-level="3" @retry="load()">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [title]) }}</UiVisuallyHidden>
        <UiSkeleton :rows="3" height="h-10" :delay="1000" :announce="false" />
      </template>
      <template #empty>
        <p class="text-sm text-ink-2" data-testid="team-counts-empty">{{ __('No hosts to count yet.') }}</p>
      </template>
      <UiTable
        :columns="columns"
        :rows="rows || []"
        row-key="host"
        :hover="false"
        :caption="title"
        :row-testid="(r: CountRow) => 'count-' + r.host"
        data-testid="team-counts-table"
      >
        <template #cell-host="{ row }">
          <span class="font-medium text-ink">{{ row.display_name || row.host }}</span>
        </template>
        <template #cell-count="{ row }">
          <span class="font-semibold text-ink max-sm:hidden">{{ nf.format(countOf(row)) }}</span>
          <span class="font-semibold text-ink sm:hidden">{{ plural(countOf(row), __('{0} booking'), __('{0} bookings'), nf.format(countOf(row))) }}</span>
        </template>
      </UiTable>
    </UiDataState>
    <p class="mt-4 text-sm text-ink-2" data-testid="team-rule">
      {{ __('For reference only. Each round robin event type picks its host by its own method and the assignment rules.') }}
      <UiLink v-if="admin" :to="settingsTo('assignment-rules')" data-testid="team-rules-link">{{ __('Assignment rules') }}</UiLink>
      <template v-else>{{ __('A Scheduler admin in your workspace sets the rules up.') }}</template>
    </p>
  </UiPanel>
</template>
