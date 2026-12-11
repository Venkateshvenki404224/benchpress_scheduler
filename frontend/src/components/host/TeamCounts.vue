<script setup lang="ts">
// Round robin counts (ux spec 44 section 6.7, plan 2.7, T-34): per host of the team, the bookings counted for round
// robin in the last 30 days, with the published rule (`team-rule`). A UiTable of Host and Bookings (priority and
// weight are gone: assignment rules with Round Robin / Load Balancing replaced them, owner decision 12 Dec 2026, D-2
// of docs/assignment-rules/40-plan.md); below 640 px each row keeps the name and the count on one line.
// Refetches on window focus and on "Refresh", so a new booking shows without a page reload. Its own states go
// through UiDataState (loading, empty "No hosts to count yet.", error with Try again, offline).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { UiButton, UiDataState, UiPanel, UiSkeleton, UiTable, UiVisuallyHidden, stateOf } from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'

export interface CountRow {
  host: string
  display_name: string
  confirmed?: number
  count?: number
}

const props = withDefaults(defineProps<{ team: string; days?: number }>(), { days: 30 })

// The server's rule text (api/host.py RULE_TEXT); used when the server sends none.
const RULE =
  "Who gets the meeting: assignment rules are checked first, highest priority first. A rule fits by event type, the day of the meeting and the invitee's answer, and picks one of its own hosts who is free at that time. If no rule fits, the event type picks from its own rotating hosts: Round robin takes turns in list order, Load balancing picks the free host with the fewest upcoming meetings."

const rows = ref<CountRow[] | null>(null)
const rule = ref('')
const loading = ref(true)
const refreshing = ref(false)
const error = ref<unknown>(null)
let seq = 0

const state = computed(() => stateOf({ loading: loading.value, data: rows.value, error: error.value }))

async function load(quiet = false) {
  const mine = ++seq
  if (quiet) refreshing.value = true
  else loading.value = true
  error.value = null
  try {
    const r = await api.get<{ rule_text?: string; rows?: CountRow[] }>('host.get_team_counts', { name: props.team, days: props.days })
    if (mine !== seq) return
    rows.value = Array.isArray(r?.rows) ? r.rows : []
    rule.value = r?.rule_text || ''
  } catch (e) {
    if (mine !== seq) return
    error.value = e
  } finally {
    if (mine === seq) loading.value = refreshing.value = false
  }
}

const nf = new Intl.NumberFormat()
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
  <UiPanel :title="__('Round robin counts')" :subtitle="plural(days, 'last {0} day', 'last {0} days')" data-testid="team-counts">
    <template #actions>
      <UiButton variant="quiet" size="sm" icon="lucide-refresh-cw" :loading="refreshing" :label="__('Refresh')" data-testid="team-counts-refresh" @click="load(true)" />
    </template>
    <UiDataState :state="state" :label="__('Round robin counts')" :heading-level="3" @retry="load()">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [__('Round robin counts')]) }}</UiVisuallyHidden>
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
        :caption="__('Round robin counts')"
        :row-testid="(r: CountRow) => 'count-' + r.host"
        data-testid="team-counts-table"
      >
        <template #cell-host="{ row }">
          <span class="font-medium text-ink">{{ row.display_name || row.host }}</span>
        </template>
        <template #cell-count="{ row }">
          <span class="font-semibold text-ink max-sm:hidden">{{ nf.format(countOf(row)) }}</span>
          <span class="font-semibold text-ink sm:hidden">{{ plural(countOf(row), '{0} booking', '{0} bookings', nf.format(countOf(row))) }}</span>
        </template>
      </UiTable>
    </UiDataState>
    <p class="mt-4 text-sm text-ink-2" data-testid="team-rule">{{ __(rule || RULE) }}</p>
  </UiPanel>
</template>
