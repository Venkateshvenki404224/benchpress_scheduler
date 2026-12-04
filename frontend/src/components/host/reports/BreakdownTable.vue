<script setup lang="ts">
// A breakdown table of the Reports page (by event type, by host): count with a share bar, held, cancelled, no-shows.
// Scrolls sideways on a phone; the first column stays readable.
import { __ } from '@/i18n'

export interface BreakdownRow {
  key: string
  label: string
  color?: string
  total: number
  held: number
  cancelled: number
  no_show: number
  share: number
}
defineProps<{ rows: BreakdownRow[]; firstColumn: string; testid: string }>()
const nf = new Intl.NumberFormat()
</script>

<template>
  <div class="overflow-x-auto" :data-testid="testid">
    <table class="table min-w-[460px]">
      <thead>
        <tr>
          <th scope="col">{{ firstColumn }}</th>
          <th scope="col" class="w-[38%]">{{ __('Bookings') }}</th>
          <th scope="col" class="text-right">{{ __('Held') }}</th>
          <th scope="col" class="text-right">{{ __('Cancelled') }}</th>
          <th scope="col" class="text-right">{{ __('No-shows') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.key" :data-testid="testid + '-row'">
          <td class="max-w-[220px]">
            <span class="flex items-center gap-2">
              <span v-if="r.color" class="size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: r.color }" aria-hidden="true"></span>
              <span class="truncate font-semibold text-ink">{{ r.label }}</span>
            </span>
          </td>
          <td>
            <span class="flex items-center gap-3">
              <span class="w-9 shrink-0 text-right font-semibold tabular-nums text-ink">{{ nf.format(r.total) }}</span>
              <span class="h-1.5 flex-1 overflow-hidden rounded-full bg-subtle" aria-hidden="true">
                <span class="block h-full rounded-full" :style="{ width: Math.max(r.share * 100, r.total ? 3 : 0) + '%', backgroundColor: '#0F8C80' }"></span>
              </span>
            </span>
          </td>
          <td class="text-right tabular-nums text-ink-muted">{{ nf.format(r.held) }}</td>
          <td class="text-right tabular-nums text-ink-muted">{{ nf.format(r.cancelled) }}</td>
          <td class="text-right tabular-nums text-ink-muted">{{ nf.format(r.no_show) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
