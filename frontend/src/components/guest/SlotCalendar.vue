<script setup lang="ts">
// Step 1: the month calendar (owner fe2, T-31; ux spec 44 §4.1 item 3) over the slot store, through UiCalendar
// (Reka Calendar). Days without times are disabled and say why in their name; the arrows stay inside the booking
// window (minValue/maxValue); 44 px cells; the month is announced by UiCalendar's polite month line. Tapping the
// selected day keeps it. Changing the month emits `update:month`, so the page loads that month once. Only the weeks
// the month needs are drawn (R1-06: a sixth empty row pushed the times down on a phone).
import { UiCalendar } from '@/components/ui'
import { __ } from '@/i18n'

defineProps<{
  date: string
  month: string
  availableDays: string[]
  minDate?: string
  maxDate?: string
  tz: string
  weekStart: 0 | 1 | 2 | 3 | 4 | 5 | 6
  loading?: boolean
}>()
const emit = defineEmits<{ 'update:date': [string | null]; 'update:month': [string] }>()
</script>

<template>
  <UiCalendar
    :model-value="date || null"
    :month="month"
    :available-days="availableDays"
    :min-value="minDate"
    :max-value="maxDate"
    :time-zone="tz"
    :week-starts-on="weekStart"
    :loading="loading"
    size="touch"
    :fixed-weeks="false"
    :aria-label="__('Choose a date')"
    data-testid="slot-calendar"
    @update:model-value="(v: string | null) => emit('update:date', v)"
    @update:month="(m: string) => emit('update:month', m)"
  >
    <template #footer><slot name="footer" /></template>
  </UiCalendar>
</template>
