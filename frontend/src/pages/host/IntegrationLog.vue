<script setup lang="ts">
// Integration log (admin). Every outside effect is a Scheduler Job row: filter by provider and status, retry a failure.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { __ } from '@/i18n'
import { UiEmptyState, UiSelect } from '@/components/ui'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import JobLogTable, { type JobRow } from '@/components/host/integrations/JobLogTable.vue'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'

const PAGE_SIZE = 20
// Sending: a booking email handed to the mail server and not confirmed sent yet (R-05)
const STATUSES = ['Sent', 'Sending', 'Skipped', 'Failed', 'Retrying', 'Queued', 'Running', 'Dead']
const route = useRoute()
const provider = ref('')
// The dashboard's "booking emails were not delivered" warning opens the log on the failed rows (?status=Failed).
const status = ref(STATUSES.includes(String(route.query.status || '')) ? String(route.query.status) : '')
const booking = ref('')
const page = ref(1)
const rows = ref<JobRow[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<unknown>(null)
const busy = ref<string | null>(null)

const providerOptions = computed(() => [
  { value: '', label: __('All providers') },
  { value: 'google', label: 'Google' },
  { value: 'zoho', label: 'Zoho' },
  { value: 'webhook', label: __('Webhooks') },
  { value: 'email', label: __('Email') },
])
const statusOptions = computed(() => [
  { value: '', label: __('All statuses') },
  ...STATUSES.map((s) => ({ value: s, label: s })),
])
const filtered = computed(() => !!(provider.value || status.value || booking.value.trim()))
const hasNext = computed(() => page.value * PAGE_SIZE < total.value)

let seq = 0
async function load() {
  const mine = ++seq
  loading.value = true
  error.value = null
  try {
    const r = await api.get<{ rows: JobRow[]; total: number }>('integrations.list_jobs', {
      booking_uid: booking.value.trim(),
      provider: provider.value,
      status: status.value,
      page: page.value,
    })
    if (mine !== seq) return
    rows.value = r.rows || []
    total.value = r.total || 0
  } catch (e) {
    if (mine === seq) error.value = e
  } finally {
    if (mine === seq) loading.value = false
  }
}
onMounted(load)
watch([provider, status], () => {
  page.value = 1
  load()
})
let timer: ReturnType<typeof setTimeout> | undefined
watch(booking, () => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    page.value = 1
    load()
  }, 350)
})
function go(p: number) {
  page.value = p
  load()
}
async function retry(r: JobRow) {
  busy.value = r.name
  try {
    const row = await api.post<JobRow>('integrations.retry_job', { name: r.name })
    rows.value = rows.value.map((x) => (x.name === r.name ? row : x))
    toast.success(__('Queued to try again'))
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <PageHeader :title="__('Integration log')" :subtitle="__('Every email, calendar, meeting, CRM and webhook step')" :back="{ label: __('Integrations'), to: '/integrations', testid: 'log-back' }">
    <template #actions>
      <button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="log-refresh" :disabled="loading" @click="load"><span class="lucide-refresh-cw size-4" aria-hidden="true"></span>{{ __('Refresh') }}</button>
    </template>
  </PageHeader>

  <section class="panel" :aria-label="__('Integration activity')">
    <div class="panel-header flex-wrap gap-3">
      <div class="grid w-full gap-3 sm:grid-cols-3">
        <UiSelect v-model="provider" :label="__('Provider')" :options="providerOptions" data-testid="filter-provider" />
        <UiSelect v-model="status" :label="__('Status')" :options="statusOptions" data-testid="filter-status" />
        <div>
          <label class="form-label" for="log-booking">{{ __('Booking') }}</label>
          <input id="log-booking" v-model="booking" class="form-input" type="search" autocomplete="off" :placeholder="__('Booking ID')" data-testid="filter-booking" />
        </div>
      </div>
    </div>
    <div class="panel-body !p-0">
      <StateMessage v-if="loading && !rows.length && !error" state="loading" :rows="5" data-testid="log-loading" />
      <div v-else-if="error" class="p-4"><StateMessage state="error" :error="error" data-testid="log-error" @retry="load" /></div>
      <UiEmptyState v-else-if="!rows.length" :panel="false" icon="lucide-list-checks" :title="filtered ? __('Nothing matches these filters') : __('No activity yet')" data-testid="log-empty">
        {{ filtered ? __('Try other filters.') : __('Steps appear here after the first booking.') }}
      </UiEmptyState>
      <JobLogTable v-else :rows="rows" :busy="busy" @retry="retry" />
    </div>
    <div v-if="total > PAGE_SIZE" class="panel-body flex items-center justify-between gap-2 border-t border-line">
      <span class="text-xs text-ink-muted">{{ __('Page {0}', [page]) }}</span>
      <div class="flex gap-2">
        <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="page <= 1" data-testid="log-prev" @click="go(page - 1)">{{ __('Previous') }}</button>
        <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="!hasNext" data-testid="log-next" @click="go(page + 1)">{{ __('Next') }}</button>
      </div>
    </div>
  </section>
</template>
