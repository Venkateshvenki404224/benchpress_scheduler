<script setup lang="ts">
// A breakdown table of the Reports page (by event type, by host) on UiTable: the count with a share bar, then held,
// cancelled and no-shows, each in its own labelled column, so cancelled and no-show are told apart by words, never
// by colour. The share bar is the one accent mark (--color-accent on a --color-sunk track) and repeats the count
// beside it. The row's own `color` (an event type colour picked by its host) is not drawn: one accent per chart
// (DS-09), the label names the row. Scrolls sideways on a phone; the first column stays readable.
import { computed } from 'vue'
import { __ } from '@/i18n'
import UiTable from '@/components/ui/UiTable.vue'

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
const props = defineProps<{ rows: BreakdownRow[]; firstColumn: string; testid: string }>()
const nf = new Intl.NumberFormat()
const columns = computed(() => [
  { key: 'label', label: props.firstColumn, class: 'max-w-[220px]' },
  { key: 'total', label: __('Bookings'), class: 'w-[38%]' },
  { key: 'held', label: __('Held'), align: 'right' as const, num: true, class: 'text-ink-2' },
  { key: 'cancelled', label: __('Cancelled'), align: 'right' as const, num: true, class: 'text-ink-2' },
  { key: 'no_show', label: __('No-shows'), align: 'right' as const, num: true, class: 'text-ink-2' },
])
</script>

<template>
  <div class="overflow-x-auto" :data-testid="testid">
    <UiTable class="min-w-[460px]" :columns="columns" :rows="rows" row-key="key" :hover="false" :row-testid="() => testid + '-row'">
      <template #cell-label="{ row }">
        <span class="block truncate font-semibold text-ink">{{ row.label }}</span>
      </template>
      <template #cell-total="{ row }">
        <span class="flex items-center gap-3">
          <span class="w-9 shrink-0 text-right font-semibold tabular-nums text-ink">{{ nf.format(row.total) }}</span>
          <span class="h-1.5 flex-1 overflow-hidden rounded-full bg-sunk" aria-hidden="true">
            <span class="block h-full rounded-full bg-accent" :style="{ width: Math.max(row.share * 100, row.total ? 3 : 0) + '%' }"></span>
          </span>
        </span>
      </template>
      <template #cell-held="{ row }">{{ nf.format(row.held) }}</template>
      <template #cell-cancelled="{ row }">{{ nf.format(row.cancelled) }}</template>
      <template #cell-no_show="{ row }">{{ nf.format(row.no_show) }}</template>
    </UiTable>
  </div>
</template>
