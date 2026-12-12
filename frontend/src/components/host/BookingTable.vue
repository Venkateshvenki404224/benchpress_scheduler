<script setup lang="ts">
// Bookings list (plan 40 S-06, ux spec 44 section 6.4). From 640 px a UiTable (When, Event, Invitee, Host for leads
// and admins, Status, actions); below 640 px the same rows restack into a list (booking-card-<uid>): the day and time
// range with the status, the invitee and the event title with "Open" at their end, then Accept and Decline in one
// 44 px row on a request, so the invitee name and the action stay in view without sideways scroll. Times use tabular figures, in the viewer's locale and the host's zone
// (lib/when). Pending rows carry Accept and Decline; every row has "Open", which pushes /bookings/<uid> (the side
// sheet). Each Open control carries data-open-uid so the sheet can give focus back to the row that opened it.
import { computed } from 'vue'
import { UiBadge, UiButton, UiLink, UiTable } from '@/components/ui'
import type { UiColumn } from '@/components/ui'
import { __ } from '@/i18n'
import { dayLabel, groupBySlot, statusTone, timeRange } from '@/lib/when'

export interface BookingRow {
  uid: string
  status: string
  event_title: string
  color: string
  kind: string
  start: string
  end: string
  invitee_name: string
  invitee_email?: string
  hosts: string[]
  location_type: string
  no_show?: boolean
}
type Grouped = BookingRow & { more: BookingRow[] }

const props = defineProps<{ rows: BookingRow[]; activeUid?: string; showHost?: boolean; busyUid?: string }>()
defineEmits<{ accept: [row: BookingRow]; decline: [row: BookingRow] }>()

const grouped = computed(() => groupBySlot(props.rows as never[]) as Grouped[])
const columns = computed<UiColumn[]>(() => [
  { key: 'when', label: __('When'), primary: true, class: 'whitespace-nowrap' },
  { key: 'event', label: __('Event') },
  { key: 'invitee', label: __('Invitee') },
  ...(props.showHost ? [{ key: 'host', label: __('Host') }] : []),
  { key: 'status', label: __('Status'), class: 'whitespace-nowrap' },
  { key: 'actions', label: __('Actions'), align: 'right' as const, action: true, class: 'whitespace-nowrap' },
])
const hostText = (r: BookingRow) => {
  const h = r.hosts || []
  return h.length > 1 ? __('{0} and {1} more', [h[0], h.length - 1]) : h[0] || ''
}
const openName = (r: BookingRow) => __('Open {0}, {1}', [r.invitee_name, dayLabel(r.start)])
const rowTestid = (r: Grouped) => 'booking-row-' + r.uid
const rowClass = (r: Grouped) => (r.uid === props.activeUid ? 'bg-sunk' : undefined)
</script>

<template>
  <div data-c="BookingTable">
    <UiTable
      :columns="columns"
      :rows="grouped"
      row-key="uid"
      :stack="false"
      :caption="__('Bookings')"
      :row-testid="rowTestid"
      :row-class="rowClass"
      class="max-sm:hidden"
      data-testid="booking-table"
    >
      <template #cell-when="{ row }">
        <div class="font-medium text-ink">{{ dayLabel(row.start) }}</div>
        <div class="text-sm tabular-nums text-ink-2">{{ timeRange(row.start, row.end) }}</div>
      </template>
      <template #cell-event="{ row }">
        <div class="text-ink">{{ row.event_title }}</div>
        <div v-if="row.more.length" class="text-sm tabular-nums text-ink-2" data-testid="seat-count">{{ __('{0} seats booked', [row.more.length + 1]) }}</div>
      </template>
      <template #cell-invitee="{ row }">
        <div class="text-ink">
          {{ row.invitee_name }}<span v-if="row.more.length" class="text-ink-2">{{ ' ' + __('and {0} more', [row.more.length]) }}</span>
        </div>
        <div v-if="!row.more.length && row.invitee_email" class="break-all text-sm text-ink-2">{{ row.invitee_email }}</div>
      </template>
      <template #cell-host="{ row }">
        <span class="text-ink-2">{{ hostText(row) }}</span>
      </template>
      <template #cell-status="{ row }">
        <span class="inline-flex flex-wrap gap-1">
          <UiBadge :tone="statusTone(row.status)">{{ __(row.status) }}</UiBadge>
          <UiBadge v-if="row.no_show" tone="warning" icon="lucide-user-x" data-testid="no-show-badge">{{ __('No-show') }}</UiBadge>
        </span>
      </template>
      <template #cell-actions="{ row }">
        <span class="inline-flex items-center justify-end gap-2">
          <template v-if="row.status === 'Pending'">
            <UiButton
              size="sm"
              :label="__('Accept')"
              :loading="busyUid === row.uid"
              :disabled="!!busyUid && busyUid !== row.uid"
              :data-testid="'accept-' + row.uid"
              @click="$emit('accept', row)"
            />
            <UiButton
              size="sm"
              variant="danger"
              :label="__('Decline')"
              :disabled="!!busyUid"
              :data-testid="'decline-' + row.uid"
              @click="$emit('decline', row)"
            />
          </template>
          <UiLink
            :to="'/bookings/' + row.uid"
            standalone
            class="text-sm font-medium"
            :aria-label="openName(row)"
            :data-open-uid="row.uid"
            :data-testid="'open-' + row.uid"
            >{{ __('Open') }}</UiLink
          >
        </span>
      </template>
    </UiTable>

    <ul class="divide-y divide-line sm:hidden" :aria-label="__('Bookings')">
      <li v-for="r in grouped" :key="r.uid" class="py-3" :class="r.uid === activeUid ? 'bg-sunk' : ''" :data-testid="'booking-card-' + r.uid">
        <p class="flex items-start justify-between gap-2 text-sm">
          <span class="min-w-0 tabular-nums text-ink-2">{{ dayLabel(r.start) }}, {{ timeRange(r.start, r.end) }}</span>
          <span class="inline-flex shrink-0 flex-wrap justify-end gap-1">
            <UiBadge :tone="statusTone(r.status)">{{ __(r.status) }}</UiBadge>
            <UiBadge v-if="r.no_show" tone="warning" icon="lucide-user-x">{{ __('No-show') }}</UiBadge>
          </span>
        </p>
        <!-- R1-05: "Open" sits at the end of the invitee and event lines, not alone on a row of its own. -->
        <div class="mt-1 flex items-center gap-2">
          <div class="min-w-0 flex-1">
            <p class="truncate font-medium text-ink">
              {{ r.invitee_name }}<template v-if="r.more.length">{{ ' ' + __('and {0} more', [r.more.length]) }}</template>
            </p>
            <p class="truncate text-sm text-ink-2">{{ r.event_title }}</p>
          </div>
          <UiButton
            size="touch"
            variant="quiet"
            class="-me-3 shrink-0"
            :to="'/bookings/' + r.uid"
            :label="__('Open')"
            :aria-label="openName(r)"
            :data-open-uid="r.uid"
          />
        </div>
        <div v-if="r.status === 'Pending'" class="mt-2 flex flex-wrap gap-2">
          <UiButton
            size="touch"
            :label="__('Accept')"
            :loading="busyUid === r.uid"
            :disabled="!!busyUid && busyUid !== r.uid"
            @click="$emit('accept', r)"
          />
          <UiButton size="touch" variant="danger" :label="__('Decline')" :disabled="!!busyUid" @click="$emit('decline', r)" />
        </div>
      </li>
    </ul>
  </div>
</template>
