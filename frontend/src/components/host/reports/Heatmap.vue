<script setup lang="ts">
// Busiest weekdays and hours: a 7 x hours grid, one teal cell per weekday and hour, darker means more bookings
// (cancelled, declined and expired ones are not counted). Hours with no bookings at either end are trimmed.
import { computed } from 'vue'
import { __ } from '@/i18n'
import { hour12 } from '@/lib/when'

const props = defineProps<{ grid: number[][] }>()
const DAYS = computed(() => {
  const base = new Date(Date.UTC(2024, 0, 1)) // a Monday
  return [0, 1, 2, 3, 4, 5, 6].map((i) => new Intl.DateTimeFormat(undefined, { weekday: 'short', timeZone: 'UTC' }).format(new Date(base.getTime() + i * 864e5)))
})
const max = computed(() => Math.max(1, ...props.grid.flat()))
const range = computed(() => {
  const used = props.grid.flatMap((row) => row.map((v, h) => (v ? h : -1))).filter((h) => h >= 0)
  const lo = Math.min(8, ...(used.length ? used : [8]))
  const hi = Math.max(18, ...(used.length ? used : [18]))
  return Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)
})
const label = (h: number) => (hour12() ? `${h % 12 || 12}${h < 12 ? 'a' : 'p'}` : String(h).padStart(2, '0'))
const level = (v: number) => (v ? 0.12 + 0.88 * (v / max.value) : 0)
</script>

<template>
  <div class="overflow-x-auto" data-testid="heatmap">
    <div class="min-w-[460px]">
      <div class="grid items-center gap-[3px]" :style="{ gridTemplateColumns: `34px repeat(${range.length}, minmax(0, 1fr))` }">
        <span></span>
        <span v-for="h in range" :key="'h' + h" class="text-center text-[10px] text-ink-faint">{{ label(h) }}</span>
        <template v-for="(d, di) in DAYS" :key="d">
          <span class="text-xs text-ink-muted">{{ d }}</span>
          <span
            v-for="h in range"
            :key="d + h"
            class="h-7 rounded-[4px]"
            :class="grid[di][h] ? '' : 'bg-subtle'"
            :style="grid[di][h] ? { backgroundColor: `rgb(15 140 128 / ${level(grid[di][h]).toFixed(2)})` } : undefined"
            :title="`${d} ${label(h)}: ${grid[di][h]} ${__('bookings')}`"
          ></span>
        </template>
      </div>
    </div>
  </div>
</template>
