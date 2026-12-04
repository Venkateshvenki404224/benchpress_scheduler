<script setup lang="ts">
// Month calendar on reka-ui's Calendar parts (design notes §6.1). Dates cross the boundary as 'YYYY-MM-DD' strings and the
// visible month as 'YYYY-MM', so callers never touch @internationalized/date.
//   <UiCalendar v-model="day" v-model:month="month" :available-days="days" :min-value="today" time-zone="Europe/Paris"
//               :loading="loading" size="lg" aria-label="Pick a date" />
// A day is unselectable when it is before minValue, after maxValue, not in availableDays (when given) or when
// isDateUnavailable(iso) returns true. Unselectable days are skipped by the arrow keys and read "..., no times".
import { computed, ref, watch } from 'vue'
import type { Ref } from 'vue'
import {
  CalendarCell,
  CalendarCellTrigger,
  CalendarGrid,
  CalendarGridBody,
  CalendarGridHead,
  CalendarGridRow,
  CalendarHeadCell,
  CalendarHeader,
  CalendarHeading,
  CalendarNext,
  CalendarPrev,
  CalendarRoot,
} from 'reka-ui'
import { __ } from '@/i18n'
import { CalendarDate, DateFormatter, getLocalTimeZone, parseDate, today } from '@internationalized/date'
import type { DateValue } from '@internationalized/date'

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: string | null
    month?: string
    availableDays?: string[] | null
    isDateUnavailable?: (iso: string) => boolean
    minValue?: string
    maxValue?: string
    weekStartsOn?: 0 | 1 | 2 | 3 | 4 | 5 | 6
    timeZone?: string
    locale?: string
    loading?: boolean
    size?: 'md' | 'lg'
    disabled?: boolean
    ariaLabel?: string
  }>(),
  { modelValue: null, availableDays: null, weekStartsOn: 1, size: 'md', ariaLabel: 'Calendar' },
)
const emit = defineEmits<{ 'update:modelValue': [string | null]; 'update:month': [string] }>()

const loc = computed(() => props.locale || (typeof navigator !== 'undefined' && navigator.language) || 'en-GB')
const tz = computed(() => props.timeZone || getLocalTimeZone())

function safeParse(s?: string | null): CalendarDate | undefined {
  if (!s) return undefined
  try {
    return parseDate(s.length === 7 ? s + '-01' : s)
  } catch {
    return undefined
  }
}
const first = (d: DateValue): DateValue => d.set({ day: 1 })
const monthKey = (d: DateValue) => `${String(d.year).padStart(4, '0')}-${String(d.month).padStart(2, '0')}`

const start: DateValue = safeParse(props.month) ?? safeParse(props.modelValue) ?? today(tz.value)
const placeholder = ref(first(start)) as Ref<DateValue>
watch(
  () => props.month,
  (m) => {
    const d = safeParse(m)
    if (d && monthKey(d) !== monthKey(placeholder.value)) placeholder.value = first(d)
  },
)
function onPlaceholder(d: DateValue) {
  placeholder.value = d
  emit('update:month', monthKey(d))
}

const selected = computed<DateValue | undefined>(() => safeParse(props.modelValue))
const minV = computed(() => safeParse(props.minValue))
const maxV = computed(() => safeParse(props.maxValue))
const available = computed(() => (props.availableDays ? new Set(props.availableDays) : null))

function blocked(d: DateValue): boolean {
  const iso = d.toString()
  if (available.value && !available.value.has(iso)) return true
  return props.isDateUnavailable ? props.isDateUnavailable(iso) : false
}
function onSelect(v: DateValue | undefined) {
  emit('update:modelValue', v ? v.toString() : null)
}

const longFmt = computed(() => new DateFormatter(loc.value, { dateStyle: 'full' }))
function label(d: DateValue): string {
  const base = longFmt.value.format(d.toDate(tz.value))
  return blocked(d) ? __('{0}, no times', [base]) : base
}
const todayIso = computed(() => today(tz.value).toString())
</script>

<template>
  <CalendarRoot
    v-slot="{ weekDays, grid }"
    v-bind="$attrs"
    :model-value="selected"
    :placeholder="placeholder"
    :locale="loc"
    :week-starts-on="weekStartsOn"
    :min-value="minV"
    :max-value="maxV"
    :is-date-disabled="blocked"
    :disabled="disabled"
    :prevent-deselect="true"
    :fixed-weeks="true"
    :aria-label="ariaLabel"
    :aria-busy="loading ? 'true' : undefined"
    class="ui-calendar w-full select-none"
    :class="loading ? 'ui-calendar-loading' : ''"
    @update:model-value="onSelect"
    @update:placeholder="onPlaceholder"
  >
    <CalendarHeader class="mb-2 flex items-center justify-between gap-2">
      <CalendarPrev
        class="btn btn-ghost btn-icon size-11 shrink-0 disabled:cursor-not-allowed disabled:opacity-40"
        :aria-label="__('Previous month')"
        ><span class="lucide-chevron-left size-5" aria-hidden="true"></span
      ></CalendarPrev>
      <CalendarHeading class="text-center text-base font-bold text-ink" />
      <CalendarNext
        class="btn btn-ghost btn-icon size-11 shrink-0 disabled:cursor-not-allowed disabled:opacity-40"
        :aria-label="__('Next month')"
        ><span class="lucide-chevron-right size-5" aria-hidden="true"></span
      ></CalendarNext>
    </CalendarHeader>
    <div v-for="m in grid" :key="m.value.toString()">
      <CalendarGrid class="w-full table-fixed border-separate border-spacing-1">
        <CalendarGridHead>
          <CalendarGridRow>
            <CalendarHeadCell
              v-for="(day, i) in weekDays"
              :key="i"
              class="pb-1 text-center text-xs font-bold uppercase text-ink-faint"
              >{{ day }}</CalendarHeadCell
            >
          </CalendarGridRow>
        </CalendarGridHead>
        <CalendarGridBody>
          <CalendarGridRow v-for="(week, wi) in m.rows" :key="wi">
            <CalendarCell v-for="d in week" :key="d.toString()" :date="d" class="p-0 text-center">
              <CalendarCellTrigger
                :day="d"
                :month="m.value"
                :aria-label="label(d)"
                class="ui-cal-day relative mx-auto flex min-h-11 w-full min-w-11 items-center justify-center rounded-md text-sm font-semibold tabular-nums transition-colors data-[outside-view]:invisible"
                :class="[
                  size === 'lg' ? 'h-11' : 'h-9 max-sm:h-11',
                  blocked(d) || disabled || (minV && d.compare(minV) < 0) || (maxV && d.compare(maxV) > 0)
                    ? 'cursor-default text-ink-disabled'
                    : 'cursor-pointer bg-primary-light text-primary-strong hover:bg-primary/20',
                  'data-[selected]:!bg-primary data-[selected]:!text-primary-fg',
                  d.toString() === todayIso ? 'ring-1 ring-primary' : '',
                ]"
              >
                <slot name="day" :date="d.toString()" :available="!blocked(d)">{{ d.day }}</slot>
              </CalendarCellTrigger>
            </CalendarCell>
          </CalendarGridRow>
        </CalendarGridBody>
      </CalendarGrid>
    </div>
    <slot name="footer" />
  </CalendarRoot>
</template>

<style scoped>
.ui-calendar-loading .ui-cal-day {
  opacity: 0.5;
}
</style>
