<script setup lang="ts">
// Per-host booking counts for the last 30 days with the published round-robin rule (plan 2.7, T-31).
// Refetches on window focus and on the Refresh button, so a new booking shows without a page reload.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiButton, UiPanel } from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'

export interface CountRow {
  host: string
  display_name: string
  priority: number | string
  weight: number
  confirmed?: number
  count?: number
}

const props = withDefaults(defineProps<{ team: string; days?: number }>(), { days: 30 })

// Word for word from plan 2.7; used when the server sends no rule_text.
const RULE =
  'Who gets the meeting: of the people free at that time we pick the highest priority, then the person with the fewest bookings for their weight in the last 30 days, then whoever was booked longest ago. A tie after that is a random pick.'

const rows = ref<CountRow[]>([])
const rule = ref('')
const loading = ref(true)
const refreshing = ref(false)
const error = ref<any>(null)
let seq = 0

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

const countOf = (r: CountRow) => Number(r.count ?? r.confirmed ?? 0)
const PRIORITY: Record<string, string> = { '1': 'High', '2': 'Medium', '3': 'Low', High: 'High', Medium: 'Medium', Low: 'Low' }
const priorityOf = (p: number | string) => __(PRIORITY[String(p)] || String(p))
const onFocus = () => load(true)

onMounted(() => {
  load()
  window.addEventListener('focus', onFocus)
})
onBeforeUnmount(() => window.removeEventListener('focus', onFocus))
watch(() => props.team, () => load())
defineExpose({ reload: () => load(true) })
</script>

<template>
  <UiPanel :title="plural(days, 'Bookings per host, last {0} day', 'Bookings per host, last {0} days')" data-testid="team-counts">
    <template #actions>
      <UiButton variant="outline" size="sm" :loading="refreshing" data-testid="team-counts-refresh" @click="load(true)">{{ __('Refresh') }}</UiButton>
    </template>
    <StateMessage v-if="loading" state="loading" :rows="3" />
    <StateMessage v-else-if="error" state="error" :error="error" @retry="load()" />
    <StateMessage v-else-if="!rows.length" state="empty" :message="__('No hosts to count yet.')" />
    <div v-else class="overflow-x-auto">
      <table class="table-hover w-full text-sm" data-testid="team-counts-table">
        <thead>
          <tr class="text-left text-xs text-ink-faint">
            <th scope="col" class="py-2 pr-3 font-semibold">{{ __('Host') }}</th>
            <th scope="col" class="py-2 pr-3 font-semibold">{{ __('Priority') }}</th>
            <th scope="col" class="py-2 pr-3 font-semibold">{{ __('Weight') }}</th>
            <th scope="col" class="py-2 text-right font-semibold">{{ __('Bookings') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="r.host" :data-testid="'count-' + r.host" class="border-t border-line">
            <td class="py-2 pr-3 font-semibold text-ink">{{ r.display_name || r.host }}</td>
            <td class="py-2 pr-3 text-ink-muted">{{ priorityOf(r.priority) }}</td>
            <td class="py-2 pr-3 text-ink-muted">{{ r.weight }}</td>
            <td class="py-2 text-right font-semibold tabular-nums text-ink">{{ countOf(r) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="mt-4 text-sm text-ink-muted" data-testid="team-rule">{{ __(rule || RULE) }}</p>
  </UiPanel>
</template>
