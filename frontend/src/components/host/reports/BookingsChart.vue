<script setup lang="ts">
// Bookings over time: a hand-made SVG bar chart (no chart library; plan 40 D-07 exception d). One series argues:
// each bar is the bookings of a day or week in the accent (--color-accent, the tenant colour at run time). The part
// of the bar that was cancelled sits at its foot as the second, muted series: the neutral --color-edge, hatched, so
// it is told apart by texture and lightness as well as by colour. The legend above the chart draws its swatches
// with the same classes and the same pattern as the marks, so the two always match (light, dark, any tenant colour).
// Every figure has a text value: the tooltip on hover and keyboard focus (one tab stop, arrow keys move between
// bars) and a visually hidden table with the same numbers (chart-table). Quiet solid grid lines, whole-number y ticks,
// thinned x labels. The width follows the container, so text never scales down on a phone. Dates arrive as
// 'YYYY-MM-DD' (a day, or the Monday of a week) and are formatted without a time zone.
// No colour literal in this folder (DS-09): every colour is a var() of src/design/tokens.css.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { __, plural, pageLocale } from '@/i18n'
import UiTable from '@/components/ui/UiTable.vue'

export interface SeriesPoint {
  date: string
  count: number
  cancelled: number
}
const props = defineProps<{ series: SeriesPoint[]; grain: 'day' | 'week' }>()

const HEIGHT = 240
const PAD = { top: 12, right: 8, bottom: 28, left: 34 }
const BAR_MAX = 24 // data-viz: bars at most 24 px thick
const RADIUS = 2 // rounded only at the data end, at most 2 px
const hatchId = `bc-hatch-${useId()}`
const hatch = `url(#${hatchId})`

const box = ref<HTMLElement | null>(null)
const width = ref(720)
let ro: ResizeObserver | undefined
onMounted(() => {
  if (!box.value) return
  width.value = Math.max(box.value.clientWidth || 720, 240)
  if (typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => box.value && (width.value = Math.max(box.value.clientWidth, 240)))
    ro.observe(box.value)
  }
})
onBeforeUnmount(() => ro?.disconnect())

/**
 * The y scale: a whole-number step of 1, 2, 2.5 or 5 times a power of ten (2.5 only once it is whole, so 25, 250),
 * the smallest that reaches the largest bar in at most five steps. Ticks are whole bookings, never 2.5 (CEO-R M11).
 * Up to 4 bookings the axis is 0 to 4 in ones.
 */
function yScale(v: number): { top: number; step: number } {
  if (v <= 4) return { top: 4, step: 1 }
  for (let pow = 1; ; pow *= 10) {
    for (const m of [1, 2, 2.5, 5]) {
      const step = m * pow
      if (!Number.isInteger(step)) continue
      const n = Math.ceil(v / step)
      if (n <= 5) return { top: n * step, step }
    }
  }
}
const scale = computed(() => yScale(Math.max(0, ...props.series.map((s) => s.count))))
const top = computed(() => scale.value.top)
const ticks = computed(() => Array.from({ length: scale.value.top / scale.value.step + 1 }, (_, i) => i * scale.value.step))
const innerW = computed(() => width.value - PAD.left - PAD.right)
const innerH = HEIGHT - PAD.top - PAD.bottom
const base = PAD.top + innerH
const slot = computed(() => innerW.value / Math.max(props.series.length, 1))
const barW = computed(() => Math.min(Math.max(slot.value * 0.62, 3), BAR_MAX))
const y = (v: number) => base - (v / top.value) * innerH

/** A bar segment from y0 (top) down to y1, its top corners rounded when `round` is set. */
function segment(x: number, y0: number, w: number, y1: number, round: boolean): string {
  const h = y1 - y0
  if (h <= 0) return ''
  const r = round ? Math.min(RADIUS, w / 2, h) : 0
  return `M${x},${y1}V${y0 + r}Q${x},${y0} ${x + r},${y0}H${x + w - r}Q${x + w},${y0} ${x + w},${y0 + r}V${y1}Z`
}

const bars = computed(() =>
  props.series.map((s, i) => {
    const x = PAD.left + slot.value * i + (slot.value - barW.value) / 2
    const cancelled = Math.min(Math.max(s.cancelled, 0), s.count)
    const active = Math.max(s.count - cancelled, 0)
    // a value above zero is never thinner than 2 px, so a single booking stays visible
    const hAll = s.count ? Math.max((s.count / top.value) * innerH, 2) : 0
    const hCancelled = cancelled ? Math.min(Math.max((cancelled / top.value) * innerH, 2), hAll) : 0
    const yTop = base - hAll
    const yCut = base - hCancelled
    // a 1 px gap in the panel colour separates the two parts when both are drawn
    const gap = active && hCancelled ? 1 : 0
    return {
      ...s,
      i,
      x,
      cx: PAD.left + slot.value * (i + 0.5),
      yTop,
      active,
      activePath: active ? segment(x, yTop, barW.value, yCut - gap, true) : '',
      cancelledPath: hCancelled ? segment(x, yCut, barW.value, base, !active) : '',
    }
  }),
)

const parse = (iso: string) => new Date(iso + 'T12:00:00Z')
const fmt = (iso: string, opts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(pageLocale(), { timeZone: 'UTC', ...opts }).format(parse(iso))
const short = (iso: string) => fmt(iso, { day: 'numeric', month: 'short' })
const long = (iso: string) =>
  props.grain === 'week' ? __('Week of {0}', [fmt(iso, { day: 'numeric', month: 'short', year: 'numeric' })]) : fmt(iso, { weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' })
const nf = new Intl.NumberFormat(pageLocale())
const tick = (n: number) => (pageLocale() ? nf.format(n) : String(n)) // English keeps its plain axis: 5000
const bookingsText = (n: number) => plural(n, __('{0} booking'), __('{0} bookings'), nf.format(n))
const cancelledText = (n: number) => __('{0} cancelled', [nf.format(n)])

// about one label per 64 px
const labelEvery = computed(() => Math.max(1, Math.ceil(64 / Math.max(slot.value, 1))))

// hover (pointer) and focus (keyboard) both open the tooltip; only one bar is a tab stop (roving tabindex)
const hover = ref<number | null>(null)
const focused = ref<number | null>(null)
const current = ref(0)
const hits: (Element | null)[] = [] // plain array: filling it during render must not trigger another render
const tip = computed(() => (hover.value === null ? null : bars.value[hover.value] || null))
const tipLeft = computed(() => {
  if (!tip.value) return 0
  return Math.min(Math.max(tip.value.cx, 90), width.value - 90)
})
function onFocus(i: number) {
  current.value = i
  focused.value = i
  hover.value = i
}
function onBlur() {
  focused.value = null
  hover.value = null
}
function onKey(e: KeyboardEvent, i: number) {
  const last = bars.value.length - 1
  const next = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: last }[e.key]
  if (next === undefined) return
  e.preventDefault()
  const to = Math.min(Math.max(next, 0), last)
  current.value = to
  nextTick(() => (hits[to] as SVGElement | null)?.focus?.())
}

const summary = computed(() => {
  const total = props.series.reduce((a, s) => a + s.count, 0)
  const cancelled = props.series.reduce((a, s) => a + s.cancelled, 0)
  return __('Bookings over time: {0} in total, {1} cancelled. Use the arrow keys to read each bar.', [nf.format(total), nf.format(cancelled)])
})
const seriesLabel = computed(() => (props.grain === 'week' ? __('Bookings per week') : __('Bookings per day')))
const tableColumns = computed(() => [
  { key: 'when', label: props.grain === 'week' ? __('Week') : __('Day') },
  { key: 'count', label: __('Bookings'), align: 'right' as const, num: true },
  { key: 'cancelled', label: __('Cancelled'), align: 'right' as const, num: true },
])
const tableRows = computed(() => props.series.map((s) => ({ key: s.date, when: long(s.date), count: nf.format(s.count), cancelled: nf.format(s.cancelled) })))
</script>

<template>
  <div ref="box" class="relative" data-testid="bookings-chart">
    <!-- legend: the same fills as the marks below -->
    <div class="mb-3 flex flex-wrap items-center justify-end gap-x-4 gap-y-1 text-xs text-ink-2" data-testid="chart-legend">
      <span class="flex items-center gap-1.5">
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><rect width="12" height="12" class="bc-mark" /></svg>{{ seriesLabel }}
      </span>
      <span class="flex items-center gap-1.5">
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><rect width="12" height="12" class="bc-mark-cancelled" :fill="hatch" /></svg>{{ __('Cancelled') }}
      </span>
    </div>

    <svg :width="width" :height="HEIGHT" :viewBox="`0 0 ${width} ${HEIGHT}`" role="none" class="block max-w-full select-none">
      <defs>
        <pattern :id="hatchId" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="4" height="4" class="bc-hatch-ground" />
          <rect width="2" height="4" class="bc-hatch-line" />
        </pattern>
      </defs>
      <g aria-hidden="true">
        <!-- the hovered or focused column: a quiet band behind its bar -->
        <rect v-if="tip" :x="PAD.left + slot * tip.i" :y="PAD.top" :width="slot" :height="innerH" class="bc-band" />
        <template v-for="t in ticks" :key="t">
          <line :x1="PAD.left" :x2="width - PAD.right" :y1="y(t)" :y2="y(t)" class="bc-grid" />
          <text :x="PAD.left - 8" :y="y(t) + 4" text-anchor="end" class="bc-axis">{{ tick(t) }}</text>
        </template>
      </g>
      <g aria-hidden="true">
        <template v-for="b in bars" :key="b.date">
          <path v-if="b.activePath" :d="b.activePath" class="bc-mark" />
          <path v-if="b.cancelledPath" :d="b.cancelledPath" class="bc-mark-cancelled" :fill="hatch" />
        </template>
      </g>
      <g aria-hidden="true">
        <template v-for="b in bars" :key="'l' + b.date">
          <text v-if="b.i % labelEvery === 0" :x="b.cx" :y="HEIGHT - 8" text-anchor="middle" class="bc-axis">{{ short(b.date) }}</text>
        </template>
      </g>
      <!-- the svg itself is role none (not img, which would hide the focusable bars); this group names the chart -->
      <g role="group" :aria-label="summary">
        <rect
          v-for="b in bars"
          :key="'h' + b.date"
          :ref="(el) => (hits[b.i] = el as Element | null)"
          :x="PAD.left + slot * b.i"
          :y="PAD.top"
          :width="slot"
          :height="innerH"
          fill="transparent"
          role="img"
          :tabindex="b.i === current ? 0 : -1"
          :aria-label="`${long(b.date)}: ${bookingsText(b.count)}, ${cancelledText(b.cancelled)}`"
          class="bc-hit"
          :class="focused === b.i ? 'bc-hit-focus' : ''"
          :data-testid="'bar-' + b.date"
          @mouseenter="hover = b.i"
          @mouseleave="hover = focused"
          @focus="onFocus(b.i)"
          @blur="onBlur"
          @keydown="onKey($event, b.i)"
        />
      </g>
    </svg>
    <div
      v-if="tip"
      role="tooltip"
      class="bc-tip pointer-events-none absolute -translate-x-1/2 px-2.5 py-1.5 text-xs"
      :style="{ left: tipLeft + 'px', top: Math.max(tip.yTop - 64, 0) + 'px' }"
      data-testid="chart-tooltip"
    >
      <p class="font-semibold">{{ long(tip.date) }}</p>
      <p class="mt-0.5 flex items-center gap-1.5 tabular-nums">
        <svg width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><rect width="8" height="8" class="bc-mark" /></svg>{{ bookingsText(tip.count) }}
      </p>
      <p class="flex items-center gap-1.5 tabular-nums">
        <svg width="8" height="8" viewBox="0 0 8 8" aria-hidden="true"><rect width="8" height="8" class="bc-mark-cancelled" :fill="hatch" /></svg>{{ cancelledText(tip.cancelled) }}
      </p>
    </div>

    <!-- the same numbers as text, for screen readers. The inner box sits wholly off the screen on the inline-start
         side (its end edge 100vw before the clipped box), so no hidden word lies under a heading or panel below
         (Hallmark gate 73), and it is as wide as its table, so nothing in it scrolls (axe scrollable-region-focusable). -->
    <div class="sr-only" data-testid="chart-table">
      <div class="absolute end-[100vw] top-0 w-max">
        <UiTable :columns="tableColumns" :rows="tableRows" row-key="key" :hover="false" :caption="seriesLabel" />
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Every colour is a token of src/design/tokens.css; the tenant layer (design/brand.js) overrides the accent. */
.bc-mark { fill: var(--color-accent); }
.bc-mark-cancelled { stroke: var(--color-edge); stroke-width: 1px; }
.bc-hatch-ground { fill: var(--color-paper-2); }
.bc-hatch-line { fill: var(--color-edge); }
.bc-grid { stroke: var(--color-line); stroke-width: 1px; }
.bc-axis { fill: var(--color-ink-2); font-size: var(--text-xs); font-variant-numeric: tabular-nums; }
.bc-band { fill: var(--color-sunk); }
.bc-hit { cursor: default; outline: none; }
.bc-hit-focus { stroke: var(--color-focus); stroke-width: 2px; }
.bc-tip {
  z-index: var(--z-tooltip);
  border-radius: var(--radius-control);
  background: var(--color-ink);
  color: var(--color-paper-2);
  box-shadow: var(--shadow-2);
}
</style>
