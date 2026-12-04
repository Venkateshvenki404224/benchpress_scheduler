<script setup lang="ts">
// Step 1: the month calendar (UiCalendar) over the slot store. Days without times are disabled; the arrows stay
// inside the booking window (minValue/maxValue). Changing the month emits `month` so the page loads that month once.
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
    size="lg"
    :aria-label="__('Choose a date')"
    data-testid="slot-calendar"
    @update:model-value="(v: string | null) => emit('update:date', v)"
    @update:month="(m: string) => emit('update:month', m)"
  >
    <template #footer><slot name="footer" /></template>
  </UiCalendar>
</template>
