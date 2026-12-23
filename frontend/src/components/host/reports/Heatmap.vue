<script setup lang="ts">
// Busiest weekdays and hours: a 7 x hours grid, one cell per weekday and hour (cancelled, declined and expired
// bookings are not counted). Hours with no bookings at either end are trimmed. A cell with bookings takes one of the
// five ramp tokens --color-ramp-1 to --color-ramp-5: lightness steps on the accent hue (the tenant's hue at run
// time, design/brand.js), never alpha. A stronger step means more bookings; in dark mode stronger is lighter, so the
// legend below the grid shows each step with the counts it stands for instead of saying "darker". An empty cell is
// only a hairline. Every figure has a text value: the cell's title on hover and a visually hidden table with the
// same numbers (heatmap-table). No colour literal in this folder (DS-09).
// When the panel is too narrow for one column per hour (a phone, R1-03), the grid turns: weekdays become the seven
// columns and hours the rows, so the whole week reads without sideways scrolling. The panel's own width decides,
// not the viewport, so a narrow panel on a wide screen turns too.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { __, plural, pageLocale } from '@/i18n'
import { hour12 } from '@/lib/when'
import UiTable from '@/components/ui/UiTable.vue'

const props = defineProps<{ grid: number[][] }>()
const STEPS = [1, 2, 3, 4, 5] as const
const RAMP = ['', 'bg-ramp-1', 'bg-ramp-2', 'bg-ramp-3', 'bg-ramp-4', 'bg-ramp-5']

const DAYS = computed(() => {
  const base = new Date(Date.UTC(2024, 0, 1)) // a Monday
  return [0, 1, 2, 3, 4, 5, 6].map((i) => new Intl.DateTimeFormat(pageLocale(), { weekday: 'short', timeZone: 'UTC' }).format(new Date(base.getTime() + i * 864e5)))
})
const DAYS_LONG = computed(() => {
  const base = new Date(Date.UTC(2024, 0, 1))
  return [0, 1, 2, 3, 4, 5, 6].map((i) => new Intl.DateTimeFormat(pageLocale(), { weekday: 'long', timeZone: 'UTC' }).format(new Date(base.getTime() + i * 864e5)))
})
const max = computed(() => Math.max(1, ...props.grid.flat()))
const range = computed(() => {
  const used = props.grid.flatMap((row) => row.map((v, h) => (v ? h : -1))).filter((h) => h >= 0)
  const lo = Math.min(8, ...(used.length ? used : [8]))
  const hi = Math.max(18, ...(used.length ? used : [18]))
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)
})
const label = (h: number) => (hour12() ? `${h % 12 || 12}${h < 12 ? 'a' : 'p'}` : String(h).padStart(2, '0'))
const nf = new Intl.NumberFormat(pageLocale())
const bookingsText = (n: number) => plural(n, __('{0} booking'), __('{0} bookings'), nf.format(n))

/** The ramp step of a count: 1 to 5, the busiest cell always on step 5; 0 for an empty cell. */
const step = (v: number) => (v ? Math.min(5, Math.max(1, Math.ceil((5 * v) / max.value))) : 0)
/** The counts each step stands for; a step no count can reach is left out of the legend. */
const legend = computed(() =>
  STEPS.map((k) => {
    const lo = Math.floor(((k - 1) * max.value) / 5) + 1
    const hi = Math.floor((k * max.value) / 5)
    return { k, lo, hi }
  })
    .filter((s) => s.lo <= s.hi)
    .map((s) => ({ ...s, text: s.lo === s.hi ? nf.format(s.lo) : __('{0} to {1}', [nf.format(s.lo), nf.format(s.hi)]) })),
)

// The width the hour-per-column grid needs: the 2.5rem day column, then 1.75rem per hour and the 0.125rem gaps.
const box = ref<HTMLElement | null>(null)
const width = ref(Number.POSITIVE_INFINITY)
const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16
const turned = computed(() => width.value < rem() * (2.5 + range.value.length * (1.75 + 0.125)))
let ro: ResizeObserver | undefined
onMounted(() => {
  const measure = () => box.value && box.value.clientWidth > 0 && (width.value = box.value.clientWidth)
  measure()
  if (typeof ResizeObserver !== 'undefined' && box.value) {
    ro = new ResizeObserver(measure)
    ro.observe(box.value)
  }
})
onBeforeUnmount(() => ro?.disconnect())

const tableColumns = computed(() => [
  { key: 'day', label: __('Day') },
  ...range.value.map((h) => ({ key: 'h' + h, label: label(h), align: 'right' as const, num: true })),
])
const tableRows = computed(() =>
  DAYS_LONG.value.map((d, di) => Object.fromEntries([['day', d], ...range.value.map((h) => ['h' + h, nf.format(props.grid[di]?.[h] || 0)])])),
)
</script>

<template>
  <div ref="box" data-testid="heatmap" :data-turned="turned ? '' : undefined">
    <!-- narrow panel: one column per weekday, one row per hour -->
    <div v-if="turned" aria-hidden="true">
      <div class="grid items-center gap-0.5" :style="{ gridTemplateColumns: `2.5rem repeat(7, minmax(0, 1fr))` }">
        <span></span>
        <span v-for="d in DAYS" :key="'d' + d" class="text-center text-xs text-ink-2">{{ d }}</span>
        <template v-for="h in range" :key="'r' + h">
          <span class="text-xs tabular-nums text-ink-2">{{ label(h) }}</span>
          <span
            v-for="(d, di) in DAYS"
            :key="d + h"
            class="h-6"
            :class="grid[di][h] ? RAMP[step(grid[di][h])] : 'bc-empty'"
            :data-step="step(grid[di][h])"
            :title="`${d} ${label(h)}: ${bookingsText(grid[di][h])}`"
          ></span>
        </template>
      </div>
    </div>
    <div v-else class="overflow-x-auto" aria-hidden="true">
      <div>
        <!-- each hour column is at least 1.75rem wide, so its label never overlaps -->
        <div class="grid items-center gap-0.5" :style="{ gridTemplateColumns: `2.5rem repeat(${range.length}, minmax(1.75rem, 1fr))` }">
          <span></span>
          <span v-for="h in range" :key="'h' + h" class="text-center text-xs tabular-nums text-ink-2">{{ label(h) }}</span>
          <template v-for="(d, di) in DAYS" :key="d">
            <span class="text-xs text-ink-2">{{ d }}</span>
            <span
              v-for="h in range"
              :key="d + h"
              class="h-7"
              :class="grid[di][h] ? RAMP[step(grid[di][h])] : 'bc-empty'"
              :data-step="step(grid[di][h])"
              :title="`${d} ${label(h)}: ${bookingsText(grid[di][h])}`"
            ></span>
          </template>
        </div>
      </div>
    </div>

    <!-- legend: the same ramp classes as the cells, each step with the counts it stands for -->
    <div class="mt-3 flex flex-wrap items-center justify-end gap-x-3 gap-y-1 text-xs text-ink-2" data-testid="heatmap-legend">
      <span>{{ __('Bookings per hour') }}</span>
      <span class="flex items-center gap-1.5">
        <span class="bc-empty inline-block size-3" aria-hidden="true"></span><span class="tabular-nums">{{ nf.format(0) }}</span>
      </span>
      <span v-for="s in legend" :key="s.k" class="flex items-center gap-1.5" :data-step="s.k">
        <span class="inline-block size-3" :class="RAMP[s.k]" aria-hidden="true"></span><span class="tabular-nums">{{ s.text }}</span>
      </span>
    </div>

    <!-- the same numbers as text, for screen readers; placed off the screen as in BookingsChart (gate 73, axe) -->
    <div class="sr-only" data-testid="heatmap-table">
      <div class="absolute end-[100vw] top-0 w-max">
        <UiTable :columns="tableColumns" :rows="tableRows" row-key="day" :hover="false" :caption="__('Bookings by weekday and hour')" />
      </div>
    </div>
  </div>
</template>

<style scoped>
/* An hour with no bookings: a hairline only, so ramp step 1 never has to compete with a grey fill. */
.bc-empty { outline: 1px solid var(--color-line); outline-offset: -1px; }
</style>
