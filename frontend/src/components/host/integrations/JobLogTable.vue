<script setup lang="ts">
// Job log rows: booking, provider, action, status, time, reason, Retry on failed rows.
import { UiTable } from '@/components/ui'
import { __ } from '@/i18n'
import { PROVIDER_NAME, relativeTime } from './state'

export interface JobRow {
  name: string
  kind: string
  provider: string
  action: string
  booking_uid: string
  status: string
  reason: string
  attempts: number
  response_code: number
  response_excerpt: string
  modified: string
}

defineProps<{ rows: JobRow[]; busy: string | null }>()
const emit = defineEmits<{ retry: [JobRow] }>()

const TONE: Record<string, string> = {
  Sent: 'bg-bc-success-bg text-bc-success-ink',
  Failed: 'bg-bc-danger-bg text-bc-danger-ink',
  Dead: 'bg-bc-danger-bg text-bc-danger-ink',
  Retrying: 'bg-bc-warning-bg text-bc-warning-ink',
  Sending: 'bg-bc-info-bg text-bc-info-ink', // handed to the mail server, not confirmed sent yet (R-05)
  Queued: 'bg-bc-info-bg text-bc-info-ink',
  Running: 'bg-bc-info-bg text-bc-info-ink',
  Skipped: '',
}
const COLUMNS = [
  { key: 'booking_uid', label: __('Booking') },
  { key: 'provider', label: __('Provider') },
  { key: 'status', label: __('Status') },
  { key: 'modified', label: __('When') },
  { key: 'reason', label: __('Reason') },
  { key: 'actions', label: '' },
]
const canRetry = (r: JobRow) => r.status === 'Failed' || r.status === 'Dead'
const when = (r: JobRow) => relativeTime(r.modified)
const providerName = (r: JobRow) => PROVIDER_NAME[(r.provider || '').toLowerCase()] || r.provider || r.kind
</script>

<template>
  <UiTable :columns="COLUMNS" :rows="rows" row-key="name" :caption="__('Integration activity')" :row-testid="(r: JobRow) => 'job-' + r.name">
    <template #cell-booking_uid="{ row }"><span class="font-mono text-xs">{{ row.booking_uid || '-' }}</span></template>
    <template #cell-provider="{ row }">
      <span class="font-semibold text-ink">{{ providerName(row) }}</span>
      <span class="block text-xs text-ink-muted">{{ row.kind }} / {{ row.action }}</span>
    </template>
    <template #cell-status="{ row }">
      <span class="badge" :class="TONE[row.status] || ''" data-testid="job-status">{{ row.status }}</span>
      <span v-if="row.attempts > 1" class="block text-xs text-ink-muted">{{ __('{0} attempts', [row.attempts]) }}</span>
    </template>
    <template #cell-modified="{ row }"><time :datetime="row.modified" :title="row.modified">{{ when(row) }}</time></template>
    <template #cell-reason="{ row }">
      <span class="text-xs" data-testid="job-reason">{{ row.reason || (row.response_code ? __('Status {0}', [row.response_code]) : '') }}</span>
      <span v-if="row.response_excerpt" class="block max-w-xs truncate text-xs text-ink-muted" :title="row.response_excerpt">{{ row.response_excerpt }}</span>
    </template>
    <template #cell-actions="{ row }">
      <button v-if="canRetry(row)" type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="busy === row.name" data-testid="job-retry" @click="emit('retry', row)">
        <span class="lucide-rotate-cw size-4" aria-hidden="true"></span>{{ __('Retry') }}
      </button>
    </template>
  </UiTable>
</template>
