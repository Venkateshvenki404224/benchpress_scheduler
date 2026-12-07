<script setup lang="ts">
// Reports (R-APP-10): KPI tiles with change against the previous equal period, bookings over time, by event type, by
// host (admins and team managers), busiest hours, CSV export of the same period and filters. Who sees what is decided
// by the server (api/reports.py); the filters offered here only mirror it. Dates are in the viewer's time zone.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import DateFilter from '@/components/host/DateFilter.vue'
import BookingsChart, { type SeriesPoint } from '@/components/host/reports/BookingsChart.vue'
import BreakdownTable, { type BreakdownRow } from '@/components/host/reports/BreakdownTable.vue'
import Heatmap from '@/components/host/reports/Heatmap.vue'
import { UiButton, UiEmptyState, UiSelect, UiSkeleton, toast } from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'
import { errorMessage } from '@/lib/errors'

interface Kpi {
  value: number
  previous: number
}
interface Report {
  scope: 'admin' | 'manager' | 'host'
  period: { preset: string; from: string; to: string; days: number; previous_from: string; previous_to: string; zone: string }
  kpis: Record<'total' | 'held' | 'cancelled' | 'no_show' | 'pending' | 'declined' | 'cancel_rate' | 'no_show_rate', Kpi>
  grain: 'day' | 'week'
  series: SeriesPoint[]
  by_event_type: { event_type: string; title: string; color: string; total: number; held: number; cancelled: number; no_show: number; share: number }[]
  by_host: { host: string; display_name: string; total: number; held: number; cancelled: number; no_show: number; share: number }[]
  heatmap: number[][]
  export_limit: number
}
interface Option {
  value: string
  label: string
}
interface Filters {
  scope: 'admin' | 'manager' | 'host'
  event_types: Option[]
  teams: Option[]
  hosts: Option[]
}

const route = useRoute()
const PRESETS = ['this_month', 'last_month', 'last_30', 'last_90', 'this_year', 'custom']
const q = (k: string) => String(route.query[k] || '')
const period = ref(PRESETS.includes(q('period')) ? q('period') : 'this_month')
const dateFrom = ref(q('from'))
const dateTo = ref(q('to'))
const eventType = ref('')
const team = ref('')
const host = ref('')

const report = ref<Report | null>(null)
const filters = ref<Filters | null>(null)
const loading = ref(true)
const error = ref<unknown>(null)
const exporting = ref(false)

const periodOptions = computed(() => [
  { label: __('This month'), value: 'this_month' },
  { label: __('Last month'), value: 'last_month' },
  { label: __('Last 30 days'), value: 'last_30' },
  { label: __('Last 90 days'), value: 'last_90' },
  { label: __('This year'), value: 'this_year' },
  { label: __('Custom range'), value: 'custom' },
])
const all = (label: string, rows?: Option[]) => [{ label, value: '' }, ...(rows || [])]
const showHost = computed(() => (filters.value?.scope || report.value?.scope) !== 'host' && !!filters.value?.hosts.length)
const ready = computed(() => period.value !== 'custom' || (!!dateFrom.value && !!dateTo.value && dateFrom.value <= dateTo.value))

function args() {
  return {
    period: period.value,
    date_from: period.value === 'custom' ? dateFrom.value : '',
    date_to: period.value === 'custom' ? dateTo.value : '',
    event_type: eventType.value,
    team: team.value,
    host: host.value,
  }
}

let seq = 0
async function load() {
  if (!ready.value) return
  const mine = ++seq
  loading.value = true
  error.value = null
  try {
    const r = await api.get<Report>('reports.get_report', args())
    if (mine !== seq) return
    report.value = r
  } catch (e) {
    if (mine !== seq) return
    error.value = e
  } finally {
    if (mine === seq) loading.value = false
  }
}
watch([period, dateFrom, dateTo, eventType, team, host], load)
onMounted(() => {
  load()
  api
    .get<Filters>('reports.get_report_filters')
    .then((f) => (filters.value = f))
    .catch(() => {
      // the filters stay hidden; the report itself shows any error
    })
})

// -- tiles ----------------------------------------------------------------------------------------------

const nf = new Intl.NumberFormat()
const pct = (v: number) => (v * 100).toFixed(v > 0 && v < 0.1 ? 1 : 0) + '%'
interface Tile {
  key: string
  label: string
  icon: string
  value: string
  sub?: string
  delta: { text: string; tone: 'good' | 'bad' | 'flat' }
  testid: string
}
function delta(cur: number, prev: number, higherIsBetter: boolean, rate = false): Tile['delta'] {
  if (rate) {
    const pp = Math.round((cur - prev) * 1000) / 10
    if (!pp) return { text: __('no change'), tone: 'flat' }
    return { text: `${pp > 0 ? '+' : '−'}${Math.abs(pp)} ${__('pts')}`, tone: pp > 0 === higherIsBetter ? 'good' : 'bad' }
  }
  if (cur === prev) return { text: __('no change'), tone: 'flat' }
  if (!prev) return { text: __('new'), tone: higherIsBetter ? 'good' : 'bad' }
  const p = Math.round(((cur - prev) / prev) * 100)
  return { text: `${p > 0 ? '+' : '−'}${Math.abs(p)}%`, tone: p > 0 === higherIsBetter ? 'good' : 'bad' }
}
const tiles = computed<Tile[]>(() => {
  const k = report.value?.kpis
  if (!k) return []
  return [
    { key: 'total', label: __('Bookings'), icon: 'lucide-calendar-check', value: nf.format(k.total.value), delta: delta(k.total.value, k.total.previous, true), testid: 'kpi-total' },
    { key: 'held', label: __('Meetings held'), icon: 'lucide-circle-check', value: nf.format(k.held.value), delta: delta(k.held.value, k.held.previous, true), testid: 'kpi-held' },
    {
      key: 'cancelled',
      label: __('Cancelled'),
      icon: 'lucide-calendar-x',
      value: nf.format(k.cancelled.value),
      sub: __('{0} of bookings', [pct(k.cancel_rate.value)]),
      delta: delta(k.cancel_rate.value, k.cancel_rate.previous, false, true),
      testid: 'kpi-cancelled',
    },
    {
      key: 'no_show',
      label: __('No-shows'),
      icon: 'lucide-user-x',
      value: nf.format(k.no_show.value),
      sub: __('{0} of meetings', [pct(k.no_show_rate.value)]),
      delta: delta(k.no_show_rate.value, k.no_show_rate.previous, false, true),
      testid: 'kpi-no-show',
    },
    { key: 'pending', label: __('Pending'), icon: 'lucide-hourglass', value: nf.format(k.pending.value), delta: delta(k.pending.value, k.pending.previous, true), testid: 'kpi-pending' },
    { key: 'declined', label: __('Declined or expired'), icon: 'lucide-circle-x', value: nf.format(k.declined.value), delta: delta(k.declined.value, k.declined.previous, false), testid: 'kpi-declined' },
  ]
})
const toneClass = { good: 'text-primary-strong', bad: 'text-[#C2410C] dark:text-[#FF8A3D]', flat: 'text-ink-faint' }
const toneIcon = { good: 'lucide-trending-up', bad: 'lucide-trending-down', flat: 'lucide-minus' }

const empty = computed(() => report.value && report.value.kpis.total.value === 0)
const byEvent = computed<BreakdownRow[]>(() => (report.value?.by_event_type || []).map((r) => ({ key: r.event_type, label: r.title, ...r })))
const byHost = computed<BreakdownRow[]>(() => (report.value?.by_host || []).map((r) => ({ key: r.host, label: r.display_name, ...r })))

const dayFmt = (iso: string, year = false) =>
  new Intl.DateTimeFormat(undefined, { timeZone: 'UTC', day: 'numeric', month: 'short', ...(year ? { year: 'numeric' } : {}) }).format(new Date(iso + 'T12:00:00Z'))
const rangeText = computed(() => {
  const p = report.value?.period
  return p ? `${dayFmt(p.from)} – ${dayFmt(p.to, true)}` : ''
})
const compareText = computed(() => {
  const p = report.value?.period
  return p ? `${dayFmt(p.previous_from)} – ${dayFmt(p.previous_to, true)}` : ''
})
const clipped = computed(() => !!report.value && report.value.kpis.total.value > report.value.export_limit)

// -- export -----------------------------------------------------------------------------------------------

async function exportCsv() {
  if (exporting.value || !ready.value) return
  exporting.value = true
  try {
    const qs = new URLSearchParams(Object.entries(args()).filter(([, v]) => v) as [string, string][])
    const res = await window.fetch('/api/method/benchpress_scheduler.api.reports.export_csv?' + qs, { credentials: 'same-origin', headers: { Accept: 'text/csv' } })
    if (!res.ok) {
      let msg = ''
      try {
        msg = JSON.parse(JSON.parse((await res.json())._server_messages || '[]')[0]).message
      } catch {
        // generic message below
      }
      throw new Error(msg || __('The export could not be created. Try again.'))
    }
    const name = /filename="?([^";]+)"?/.exec(res.headers.get('Content-Disposition') || '')?.[1] || 'bookings.csv'
    const url = URL.createObjectURL(await res.blob())
    const a = document.createElement('a')
    a.href = url
    a.download = name
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 2000)
    toast.success(__('Export downloaded'))
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <PageHeader :title="__('Reports')" :subtitle="rangeText">
    <template #actions>
      <UiButton variant="outline" icon="lucide-download" :loading="exporting" :disabled="!ready || !report || !!empty" data-testid="export-csv" @click="exportCsv">
        {{ __('Export CSV') }}
      </UiButton>
    </template>
  </PageHeader>

  <div class="mb-4 grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap" data-testid="report-filters">
    <div class="col-span-2 sm:w-44">
      <UiSelect v-model="period" :label="__('Period')" :options="periodOptions" data-testid="filter-period" />
    </div>
    <template v-if="period === 'custom'">
      <DateFilter v-model="dateFrom" :label="__('From')" />
      <DateFilter v-model="dateTo" :label="__('To')" />
    </template>
    <div v-if="filters?.event_types.length" class="sm:w-52">
      <UiSelect v-model="eventType" :label="__('Event type')" :options="all(__('All event types'), filters.event_types)" data-testid="filter-event-type" />
    </div>
    <div v-if="filters && filters.teams.length && filters.scope !== 'host'" class="sm:w-48">
      <UiSelect v-model="team" :label="__('Team')" :options="all(__('All teams'), filters.teams)" data-testid="filter-team" />
    </div>
    <div v-if="showHost" class="sm:w-48">
      <UiSelect v-model="host" :label="__('Host')" :options="all(__('All hosts'), filters?.hosts)" data-testid="filter-host" />
    </div>
  </div>

  <p v-if="!ready" class="panel p-5 text-sm text-ink-muted" data-testid="report-pick-dates">{{ __('Pick a start and an end date to see the report.') }}</p>

  <div v-else-if="loading && !report" class="grid gap-4" data-testid="report-loading" aria-busy="true">
    <div class="grid gap-3 min-[480px]:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
      <div v-for="i in 6" :key="i" class="skeleton h-[104px] rounded-md"></div>
    </div>
    <UiSkeleton :rows="1" height="h-[300px]" :delay="0" />
  </div>
  <StateMessage v-else-if="error && !report" state="error" :error="error" data-testid="report-error" @retry="load" />

  <div v-else-if="report" class="grid grid-cols-1 gap-4" :class="loading ? 'opacity-60 transition-opacity' : ''" data-testid="report" :aria-busy="loading">
    <StateMessage v-if="error" state="error" :error="error" data-testid="report-error" @retry="load" />

    <div class="grid gap-3 min-[480px]:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6" data-testid="kpis">
      <div v-for="t in tiles" :key="t.key" class="panel flex min-w-0 flex-col gap-1 p-4" :data-testid="t.testid">
        <p class="flex items-center gap-2 text-xs font-semibold text-ink-muted">
          <span class="size-4 text-ink-faint" :class="t.icon" aria-hidden="true"></span>{{ t.label }}
        </p>
        <p class="text-[28px] font-bold leading-9 tabular-nums text-ink" data-testid="kpi-value">{{ t.value }}</p>
        <p v-if="t.sub" class="text-xs text-ink-muted">{{ t.sub }}</p>
        <p class="mt-auto flex items-center gap-1 whitespace-nowrap pt-1 text-xs font-semibold" :class="toneClass[t.delta.tone]" data-testid="kpi-delta">
          <span class="size-3.5" :class="toneIcon[t.delta.tone]" aria-hidden="true"></span>{{ t.delta.text }}
          <span class="whitespace-nowrap font-normal text-ink-faint">{{ __('vs previous') }}</span>
        </p>
      </div>
    </div>

    <UiEmptyState v-if="empty" icon="lucide-chart-column" :title="__('No bookings in this period')" :panel="true" class="!mt-4 !max-w-lg" data-testid="report-empty">
      {{ __('Try a longer period or clear the filters. Bookings appear here as soon as someone books.') }}
    </UiEmptyState>

    <template v-else>
      <section class="panel min-w-0" :aria-label="__('Bookings over time')" data-testid="chart-panel">
        <div class="panel-header">
          <h2 class="panel-title">{{ __('Bookings over time') }}</h2>
          <div class="flex items-center gap-4 text-xs text-ink-muted">
            <span class="flex items-center gap-1.5"><span class="size-2.5 rounded-full bg-[#0F8C80]"></span>{{ report.grain === 'week' ? __('Per week') : __('Per day') }}</span>
            <span class="flex items-center gap-1.5"><span class="size-2.5 rounded-full bg-[#FF8A3D]"></span>{{ __('Cancelled') }}</span>
          </div>
        </div>
        <div class="panel-body"><BookingsChart :series="report.series" :grain="report.grain" /></div>
      </section>

      <div class="grid grid-cols-1 items-start gap-4" :class="report.by_host.length ? 'xl:grid-cols-2' : ''">
        <section class="panel min-w-0" :aria-label="__('By event type')" data-testid="by-event-type">
          <div class="panel-header"><h2 class="panel-title">{{ __('By event type') }}</h2></div>
          <BreakdownTable :rows="byEvent" :first-column="__('Event type')" testid="event-table" />
        </section>
        <section v-if="report.by_host.length" class="panel min-w-0" :aria-label="__('By host')" data-testid="by-host">
          <div class="panel-header"><h2 class="panel-title">{{ __('By host') }}</h2></div>
          <BreakdownTable :rows="byHost" :first-column="__('Host')" testid="host-table" />
        </section>
      </div>

      <section class="panel min-w-0" :aria-label="__('Busiest times')" data-testid="busiest">
        <div class="panel-header">
          <h2 class="panel-title">{{ __('Busiest days and hours') }}</h2>
          <span class="text-xs text-ink-muted">{{ __('Darker means more bookings') }}</span>
        </div>
        <div class="panel-body"><Heatmap :grid="report.heatmap" /></div>
      </section>

      <p class="text-xs text-ink-faint" data-testid="report-note">
        {{ __('Dates are in {0}. Changes compare with {1}.', [report.period.zone, compareText]) }}
        <template v-if="clipped">{{ ' ' + plural(report.export_limit, 'The CSV export holds the first {0} booking.', 'The CSV export holds the first {0} bookings.', nf.format(report.export_limit)) }}</template>
      </p>
    </template>
  </div>
</template>
