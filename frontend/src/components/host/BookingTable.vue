<script setup lang="ts">
// Bookings list: a table from 768 px, stacked cards below. Rows are links to /bookings/:uid (the drawer). Times are in
// the host's zone with the zone name. Accept and Decline show on Pending rows.
import { RouterLink } from 'vue-router'
import { UiBadge } from '@/components/ui'
import { computed } from 'vue'
import { dayLabel, groupBySlot, statusTone, timeRange, zoneLabel } from '@/lib/when'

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
const props = defineProps<{ rows: BookingRow[]; activeUid?: string; showHost?: boolean }>()
const grouped = computed(() => groupBySlot(props.rows as never[]) as (BookingRow & { more: BookingRow[] })[])
defineEmits<{ accept: [row: BookingRow]; decline: [row: BookingRow] }>()
</script>

<template>
  <div data-c="BookingTable">
    <p class="mb-2 text-xs text-ink-faint" data-testid="zone-note">{{ __('Times shown in {0}', [zoneLabel()]) }}</p>
    <div class="hidden overflow-x-auto md:block">
      <table class="table table-hover" data-testid="booking-table">
        <caption class="sr-only">{{ __('Bookings') }}</caption>
        <thead>
          <tr>
            <th scope="col">{{ __('When') }}</th>
            <th scope="col">{{ __('Event') }}</th>
            <th scope="col">{{ __('Invitee') }}</th>
            <th v-if="showHost" scope="col">{{ __('Host') }}</th>
            <th scope="col">{{ __('Status') }}</th>
            <th scope="col"><span class="sr-only">{{ __('Actions') }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in grouped" :key="r.uid" :class="r.uid === activeUid ? 'bg-primary-light/40' : ''" :data-testid="'booking-row-' + r.uid">
            <td class="whitespace-nowrap">
              <RouterLink :to="'/bookings/' + r.uid" class="font-semibold text-ink hover:text-primary" :data-testid="'open-' + r.uid">{{ dayLabel(r.start) }}</RouterLink>
              <div class="text-xs tabular-nums text-ink-muted">{{ timeRange(r.start, r.end) }}</div>
            </td>
            <td>
              <span class="flex items-center gap-2">
                <span class="size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: r.color }" aria-hidden="true"></span>
                <span class="font-semibold text-ink">{{ r.event_title }}</span>
              </span>
              <div class="text-xs text-ink-faint">{{ r.kind }}</div>
            </td>
            <td>
              <div class="text-ink">{{ r.invitee_name }}<span v-if="r.more.length" class="text-ink-muted">{{ ' ' + __('and {0} more', [r.more.length]) }}</span></div>
              <div v-if="!r.more.length" class="text-xs text-ink-muted">{{ r.invitee_email }}</div>
              <div v-else class="text-xs font-semibold text-ink-muted" data-testid="seat-count">{{ __('{0} seats booked', [r.more.length + 1]) }}</div>
            </td>
            <td v-if="showHost" class="text-ink-muted">{{ (r.hosts || []).join(', ') }}</td>
            <td class="whitespace-nowrap"><UiBadge :tone="statusTone(r.status)">{{ __(r.status) }}</UiBadge><UiBadge v-if="r.no_show" tone="attention" icon="lucide-user-x" class="ml-1" data-testid="no-show-badge">{{ __('No-show') }}</UiBadge></td>
            <td class="whitespace-nowrap text-right">
              <template v-if="r.status === 'Pending'">
                <button type="button" class="btn btn-primary btn-sm mr-1" :data-testid="'accept-' + r.uid" @click="$emit('accept', r)">{{ __('Accept') }}</button>
                <button type="button" class="btn btn-outline-danger btn-sm" :data-testid="'decline-' + r.uid" @click="$emit('decline', r)">{{ __('Decline') }}</button>
              </template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <ul class="divide-y divide-line md:hidden">
      <li v-for="r in grouped" :key="r.uid" class="py-3" :data-testid="'booking-card-' + r.uid">
        <RouterLink :to="'/bookings/' + r.uid" class="block">
          <p class="flex items-baseline justify-between gap-2 text-sm">
            <span class="font-semibold text-ink">{{ dayLabel(r.start) }}</span>
            <span class="flex items-center gap-1"><UiBadge :tone="statusTone(r.status)">{{ __(r.status) }}</UiBadge><UiBadge v-if="r.no_show" tone="attention" icon="lucide-user-x">{{ __('No-show') }}</UiBadge></span>
          </p>
          <p class="text-xs tabular-nums text-ink-muted">{{ timeRange(r.start, r.end) }}</p>
          <p class="mt-1 flex min-w-0 items-center gap-2 text-sm">
            <span class="size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: r.color }" aria-hidden="true"></span>
            <span class="truncate font-semibold text-ink">{{ r.event_title }}</span>
            <span class="shrink-0 text-ink-muted">·</span>
            <span class="truncate text-ink-muted">{{ r.invitee_name }}<template v-if="r.more.length">{{ ' ' + __('and {0} more', [r.more.length]) }}</template></span>
          </p>
        </RouterLink>
        <div v-if="r.status === 'Pending'" class="mt-2 flex gap-2">
          <button type="button" class="btn btn-primary btn-sm" @click="$emit('accept', r)">{{ __('Accept') }}</button>
          <button type="button" class="btn btn-outline-danger btn-sm" @click="$emit('decline', r)">{{ __('Decline') }}</button>
        </div>
      </li>
    </ul>
  </div>
</template>
