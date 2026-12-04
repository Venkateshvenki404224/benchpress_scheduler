<script setup lang="ts">
// Bookings over time: a hand-made SVG bar chart (no chart library). Teal bars are the bookings of the day or week,
// the amber part at the foot of a bar is how many of them were cancelled. Quiet grid lines, four y ticks, thinned
// x labels, a tooltip on hover and keyboard focus. The width follows the container, so text never scales down on a
// phone. Dates arrive as 'YYYY-MM-DD' (a day, or the Monday of a week) and are formatted without a time zone.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { __ } from '@/i18n'

export interface SeriesPoint {
  date: string
  count: number
  cancelled: number
}
const props = defineProps<{ series: SeriesPoint[]; grain: 'day' | 'week' }>()

const SERIES = '#0F8C80'
const ACCENT = '#FF8A3D'
const HEIGHT = 240
const PAD = { top: 12, right: 8, bottom: 28, left: 34 }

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

/** A round maximum above the largest bar, in steps of 1, 2, 5, 10. */
function niceMax(v: number): number {
  if (v <= 4) return 4
  const pow = 10 ** Math.floor(Math.log10(v))
  for (const m of [1, 2, 2.5, 5, 10]) if (m * pow >= v) return m * pow
  return 10 * pow
}
const top = computed(() => niceMax(Math.max(0, ...props.series.map((s) => s.count))))
const ticks = computed(() => [0, 1, 2, 3, 4].map((i) => (top.value / 4) * i))
const innerW = computed(() => width.value - PAD.left - PAD.right)
const innerH = HEIGHT - PAD.top - PAD.bottom
const slot = computed(() => innerW.value / Math.max(props.series.length, 1))
const barW = computed(() => Math.min(Math.max(slot.value * 0.62, 3), 36))
const y = (v: number) => PAD.top + innerH - (v / top.value) * innerH

const bars = computed(() =>
  props.series.map((s, i) => {
    const x = PAD.left + slot.value * i + (slot.value - barW.value) / 2
    const active = Math.max(s.count - s.cancelled, 0)
    return {
      ...s,
      i,
      x,
      cx: PAD.left + slot.value * (i + 0.5),
      yTop: y(s.count),
      h: s.count ? Math.max((s.count / top.value) * innerH, 2) : 0,
      hCancelled: s.cancelled ? Math.max((s.cancelled / top.value) * innerH, 2) : 0,
      active,
    }
  }),
)

const parse = (iso: string) => new Date(iso + 'T12:00:00Z')
const fmt = (iso: string, opts: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat(undefined, { timeZone: 'UTC', ...opts }).format(parse(iso))
const short = (iso: string) => fmt(iso, { day: 'numeric', month: 'short' })
const long = (iso: string) =>
  props.grain === 'week' ? __('Week of {0}', [fmt(iso, { day: 'numeric', month: 'short', year: 'numeric' })]) : fmt(iso, { weekday: 'long', day: 'numeric', month: 'short', year: 'numeric' })

// about one label per 64 px
const labelEvery = computed(() => Math.max(1, Math.ceil(64 / Math.max(slot.value, 1))))

const hover = ref<number | null>(null)
const tip = computed(() => (hover.value === null ? null : bars.value[hover.value] || null))
const tipLeft = computed(() => {
  if (!tip.value) return 0
  return Math.min(Math.max(tip.value.cx, 90), width.value - 90)
})
const summary = computed(() => {
  const total = props.series.reduce((a, s) => a + s.count, 0)
  return __('Bookings over time: {0} in total', [total])
})
</script>

<template>
  <div ref="box" class="relative" data-testid="bookings-chart">
    <svg :width="width" :height="HEIGHT" :viewBox="`0 0 ${width} ${HEIGHT}`" role="img" :aria-label="summary" class="block max-w-full select-none">
      <g>
        <template v-for="t in ticks" :key="t">
          <line :x1="PAD.left" :x2="width - PAD.right" :y1="y(t)" :y2="y(t)" class="stroke-line" stroke-width="1" :stroke-dasharray="t === 0 ? undefined : '3 4'" :opacity="t === 0 ? 1 : 0.7" />
          <text :x="PAD.left - 8" :y="y(t) + 4" text-anchor="end" class="fill-ink-faint text-[11px] tabular-nums">{{ Math.round(t * 10) / 10 }}</text>
        </template>
      </g>
      <g>
        <template v-for="b in bars" :key="b.date">
          <rect v-if="b.h" :x="b.x" :y="PAD.top + innerH - b.h" :width="barW" :height="b.h" rx="3" :fill="SERIES" :opacity="hover === null || hover === b.i ? 1 : 0.55" />
          <!-- cancelled part: square top, sits at the foot of the bar -->
          <rect v-if="b.hCancelled" :x="b.x" :y="PAD.top + innerH - b.hCancelled" :width="barW" :height="b.hCancelled" :rx="b.hCancelled >= b.h - 1 ? 3 : 0" :fill="ACCENT" :opacity="hover === null || hover === b.i ? 1 : 0.55" />
        </template>
      </g>
      <g>
        <template v-for="b in bars" :key="'l' + b.date">
          <text v-if="b.i % labelEvery === 0" :x="b.cx" :y="HEIGHT - 8" text-anchor="middle" class="fill-ink-faint text-[11px]">{{ short(b.date) }}</text>
        </template>
      </g>
      <g>
        <rect
          v-for="b in bars"
          :key="'h' + b.date"
          :x="PAD.left + slot * b.i"
          :y="PAD.top"
          :width="slot"
          :height="innerH"
          fill="transparent"
          tabindex="0"
          :aria-label="`${long(b.date)}: ${b.count} ${__('bookings')}, ${b.cancelled} ${__('cancelled')}`"
          class="cursor-default outline-none focus-visible:fill-[rgb(15_140_128/0.10)]"
          :data-testid="'bar-' + b.date"
          @mouseenter="hover = b.i"
          @mouseleave="hover = null"
          @focus="hover = b.i"
          @blur="hover = null"
        />
      </g>
    </svg>
    <div
      v-if="tip"
      role="tooltip"
      class="pointer-events-none absolute z-10 -translate-x-1/2 rounded-md bg-ink px-2.5 py-1.5 text-xs text-surface shadow-bc-raised"
      :style="{ left: tipLeft + 'px', top: Math.max(tip.yTop - 64, 0) + 'px' }"
      data-testid="chart-tooltip"
    >
      <p class="font-semibold">{{ long(tip.date) }}</p>
      <p class="mt-0.5 flex items-center gap-1.5 tabular-nums"><span class="size-2 rounded-full" :style="{ backgroundColor: SERIES }"></span>{{ tip.count }} {{ __('bookings') }}</p>
      <p class="flex items-center gap-1.5 tabular-nums"><span class="size-2 rounded-full" :style="{ backgroundColor: ACCENT }"></span>{{ tip.cancelled }} {{ __('cancelled') }}</p>
    </div>
  </div>
</template>
