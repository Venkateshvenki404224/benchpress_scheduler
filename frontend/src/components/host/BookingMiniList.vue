<script setup lang="ts">
// Compact booking rows for the Dashboard (design notes 4.2): time range, colour dot + event title, invitee, location
// icon. `showDate` adds the day (Upcoming). `pending` adds Accept and Decline buttons per row (emits, the page acts).
// Times are shown in the host's zone with the zone name (UTC is only the wire format).
import { computed } from 'vue'
import { groupBySlot, timeRange as whenRange, zoneLabel } from '@/lib/when'
import { session } from '@/stores/session'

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
}

const props = defineProps<{ rows: BookingRow[]; showDate?: boolean; pending?: boolean; busyUid?: string | null }>()
defineEmits<{ accept: [row: BookingRow]; decline: [row: BookingRow] }>()

function zone(): string {
  const tz = session.host?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone
  try {
    new Intl.DateTimeFormat(undefined, { timeZone: tz }) // only checks the zone; the viewer's locale, never a pinned one
    return tz
  } catch {
    return 'UTC'
  }
}
const h12 = () => (session.host?.time_format || session.settings?.time_format || '12h') !== '24h'

function fmt(iso: string, opts: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat(undefined, { timeZone: zone(), hour12: h12(), ...opts }).format(new Date(iso))
}
const timeRange = (r: BookingRow) => whenRange(r.start, r.end)
const day = (r: BookingRow) => fmt(r.start, { weekday: 'short', day: 'numeric', month: 'short' })
const grouped = computed(() => groupBySlot(props.rows as never[]) as (BookingRow & { more: BookingRow[] })[])

const ICONS: Record<string, string> = {
  jitsi: 'lucide-video',
  'google meet': 'lucide-video',
  'zoho meeting': 'lucide-video',
  custom: 'lucide-link',
  'custom link': 'lucide-link',
  phone: 'lucide-phone',
  'in person': 'lucide-map-pin',
}
const icon = (r: BookingRow) => ICONS[(r.location_type || '').toLowerCase()] || 'lucide-video'
</script>

<template>
  <div data-c="BookingMiniList">
  <p class="pt-3 text-xs text-ink-faint" data-testid="zone-note">{{ __('Times shown in {0}', [zoneLabel()]) }}</p>
  <ul class="divide-y divide-line">
    <li v-for="r in grouped" :key="r.uid" class="flex flex-wrap items-center gap-x-3 gap-y-2 py-3" :data-testid="'booking-row-' + r.uid">
      <div class="w-full min-w-0 flex-1 sm:w-auto">
        <p class="flex flex-wrap items-baseline gap-x-2 text-sm">
          <span v-if="showDate" class="font-semibold text-ink">{{ day(r) }}</span>
          <span class="tabular-nums" :class="showDate ? 'text-ink-muted' : 'font-semibold text-ink'">{{ timeRange(r) }}</span>
        </p>
        <p class="mt-0.5 flex min-w-0 items-center gap-2 text-sm">
          <span class="size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: r.color }" aria-hidden="true"></span>
          <span class="min-w-0 break-words font-semibold text-ink">{{ r.event_title }}</span>
          <span v-if="r.more.length" class="badge shrink-0" data-testid="seat-count">{{ __('{0} seats', [r.more.length + 1]) }}</span>
          <span class="size-4 shrink-0 text-ink-muted" :class="icon(r)" :title="r.location_type" aria-hidden="true"></span>
        </p>
        <p class="mt-0.5 break-words pl-[1.125rem] text-sm text-ink-muted" data-testid="row-invitee">{{ r.invitee_name }}<template v-if="r.more.length">{{ ' ' + __('and {0} more', [r.more.length]) }}</template></p>
      </div>
      <div v-if="pending" class="flex shrink-0 items-center gap-2">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="busyUid === r.uid"
          :data-testid="'accept-' + r.uid"
          @click="$emit('accept', r)"
        >
          {{ __('Accept') }}
        </button>
        <button
          type="button"
          class="btn btn-outline btn-sm"
          :disabled="busyUid === r.uid"
          :data-testid="'decline-' + r.uid"
          @click="$emit('decline', r)"
        >
          {{ __('Decline') }}
        </button>
      </div>
    </li>
  </ul>
  </div>
</template>
