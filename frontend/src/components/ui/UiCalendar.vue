<script setup lang="ts">
// UiCalendar: a month grid to pick one day (plan 40 T-17, wave 1b; 31 section 2.5.2; REQ STD-04).
// Reka: https://reka-ui.com/docs/components/calendar
//   parts: CalendarRoot, CalendarHeader, CalendarHeading, CalendarPrev, CalendarNext, CalendarGrid*, CalendarCell,
//   CalendarCellTrigger; plus our own aria-live="polite" month line, because Reka's hidden heading is not a live region.
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/datepicker-dialog/ (the grid part)
// Keyboard: Arrows move by day and week; Page Up and Page Down by month; Home and End to the start and end of the
//   week; Enter or Space picks. Days that cannot be picked are skipped by the arrows.
//
//   <UiCalendar v-model="day" v-model:month="month" :available-days="days" :min-value="today" time-zone="Europe/Paris"
//               :loading="loading" size="touch" :aria-label="__('Choose a date')" data-testid="slot-calendar" />
//
// Dates cross the boundary as 'YYYY-MM-DD' strings and the visible month as 'YYYY-MM', so callers never touch
// @internationalized/date. A day cannot be picked when it is before minValue, after maxValue, not in availableDays
// (when given) or when isDateUnavailable(iso) is true. Each such day carries its reason in words in its accessible
// name ("..., no times", "..., not open for booking"), or the caller's own from dayReason(iso). With availableDays a
// day that can be picked ends in "available". Today adds "today". Tapping the selected day keeps it (no deselect).
// Sizes: `touch` and `lg` give 44 px cells; `sm` and `md` give 36 px cells, and 44 px under a coarse pointer.
// Attributes (data-testid) go to the calendar root. Colours come from the tokens only (app/DESIGN.md, Controls).
import { computed, nextTick, ref, watch } from 'vue'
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
import { __, pageLocale } from '@/i18n'
import { CalendarDate, DateFormatter, getLocalTimeZone, parseDate, today } from '@internationalized/date'
import type { DateValue } from '@internationalized/date'
import type { UiSize } from './types'

defineOptions({ name: 'UiCalendar', inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: string | null
    month?: string
    availableDays?: string[] | null
    isDateUnavailable?: (iso: string) => boolean
    /** The words for why a day cannot be picked, in place of the default ones; return nothing to keep the default. */
    dayReason?: (iso: string) => string | null | undefined
    minValue?: string
    maxValue?: string
    weekStartsOn?: 0 | 1 | 2 | 3 | 4 | 5 | 6
    timeZone?: string
    locale?: string
    loading?: boolean
    size?: UiSize
    disabled?: boolean
    ariaLabel?: string
    /** Always six week rows (true: a popover keeps its height from month to month), or only the weeks the month needs. */
    fixedWeeks?: boolean
  }>(),
  { modelValue: null, availableDays: null, weekStartsOn: 1, size: 'md', fixedWeeks: true },
)
const emit = defineEmits<{ 'update:modelValue': [string | null]; 'update:month': [string] }>()

const loc = computed(() => props.locale || pageLocale() || (typeof navigator !== 'undefined' && navigator.language) || 'en-GB')
const tz = computed(() => props.timeZone || getLocalTimeZone())
const touch = computed(() => props.size === 'touch' || props.size === 'lg')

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

// The month line for screen readers. It starts empty, so nothing is read on load, and gets the new month and year
// each time the visible month changes (arrows, Page Up/Down, keyboard moving across a month edge, or the caller).
const monthFmt = computed(() => new DateFormatter(loc.value, { month: 'long', year: 'numeric', timeZone: tz.value }))
const monthLine = ref('')
watch(
  () => monthKey(placeholder.value),
  (now, before) => {
    if (before !== undefined && now !== before) monthLine.value = monthFmt.value.format(placeholder.value.toDate(tz.value))
  },
)

watch(
  () => props.month,
  (m) => {
    const d = safeParse(m)
    if (d && monthKey(d) !== monthKey(placeholder.value)) placeholder.value = first(d)
  },
)
function onPlaceholder(d: DateValue) {
  const changed = monthKey(d) !== monthKey(placeholder.value)
  placeholder.value = d
  if (changed) emit('update:month', monthKey(d))
}

// Page Up / Page Down (Shift: a year), done here and not by Reka (APG date picker: focus moves to the same day of the
// next or previous month). A month whose times are still loading has every day closed, so Reka's own handler found no
// day it could focus and focus fell to <body> (T-38 apg-datepicker, booking page). Here focus goes to that day even
// while it is closed (tabindex -1, still read with its reason); once the times arrive it moves to the nearest day that
// can be picked. Arrows, Home and End stay Reka's.
const rootRef = ref<{ $el?: HTMLElement } | null>(null)
const rootEl = () => rootRef.value?.$el as HTMLElement | undefined
function cellOf(iso: string) {
  return rootEl()?.querySelector<HTMLElement>(`[data-value^="${iso}"]:not([data-outside-view])`) ?? null
}
function focusCell(el: HTMLElement) {
  if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1')
  el.focus()
}
function onPageKey(e: KeyboardEvent) {
  if ((e.key !== 'PageUp' && e.key !== 'PageDown') || e.ctrlKey || e.metaKey || e.altKey) return
  const from = safeParse((e.target as HTMLElement | null)?.dataset?.value?.slice(0, 10))
  if (!from) return
  e.preventDefault()
  e.stopPropagation()
  const step = e.key === 'PageDown' ? 1 : -1
  let target: DateValue = e.shiftKey ? from.add({ years: step }) : from.add({ months: step })
  if (minV.value && target.compare(minV.value) < 0) target = minV.value
  if (maxV.value && target.compare(maxV.value) > 0) target = maxV.value
  if (target.compare(from) === 0) return
  onPlaceholder(target)
  void focusWhenThere(target.toString())
}
// The new month's cells can come a render or more after the placeholder changes (Reka rebuilds the grid, and the
// caller may answer update:month with a loading state), so one nextTick found no cell and focus fell to <body> with
// the old month's cell (T-38 apg-datepicker, booking page at 390 px; close-out T-51). Look a frame at a time, at most
// about half a second, as trackOpenPopup does.
let pageTurn = 0
async function focusWhenThere(iso: string) {
  const mine = ++pageTurn
  for (let i = 0; i < 30 && mine === pageTurn; i++) {
    await nextTick()
    const el = cellOf(iso)
    if (el && mine === pageTurn) return focusCell(el)
    await new Promise((r) => setTimeout(r, 16))
  }
}
// Once the month's times are in: a closed day that holds focus hands it to the nearest day that can be picked.
watch(
  () => [props.loading, props.availableDays],
  () =>
    nextTick(() => {
      const root = rootEl()
      const a = document.activeElement as HTMLElement | null
      if (props.loading || !root || !a || !root.contains(a) || !a.dataset.value || !a.hasAttribute('data-disabled')) return
      const open = [...root.querySelectorAll<HTMLElement>('[data-value]:not([data-disabled]):not([data-outside-view])')]
      if (!open.length) return
      const at = a.dataset.value
      const next = open.find((c) => (c.dataset.value || '') >= at) || open[open.length - 1]
      const d = safeParse(next.dataset.value?.slice(0, 10))
      if (d) placeholder.value = d
      focusCell(next)
    }),
)

const selected = computed<DateValue | undefined>(() => safeParse(props.modelValue))
const minV = computed(() => safeParse(props.minValue))
const maxV = computed(() => safeParse(props.maxValue))
const available = computed(() => (props.availableDays ? new Set(props.availableDays) : null))

const outOfRange = (d: DateValue) => !!((minV.value && d.compare(minV.value) < 0) || (maxV.value && d.compare(maxV.value) > 0))
function blocked(d: DateValue): boolean {
  const iso = d.toString()
  if (available.value && !available.value.has(iso)) return true
  return props.isDateUnavailable ? props.isDateUnavailable(iso) : false
}
const closed = (d: DateValue) => props.disabled || outOfRange(d) || blocked(d)

function onSelect(v: DateValue | undefined) {
  // Reka's preventDeselect keeps the selected day, so a tap on it sends the same day again (a date filter closes
  // on it); an empty value is never sent.
  if (v) emit('update:modelValue', v.toString())
}

const longFmt = computed(() => new DateFormatter(loc.value, { dateStyle: 'full', timeZone: tz.value }))
const todayIso = computed(() => today(tz.value).toString())

function reason(d: DateValue): string {
  const own = props.dayReason?.(d.toString())
  if (own) return own
  if (outOfRange(d)) return __('not open for booking')
  if (props.disabled) return __('cannot be picked now')
  return __('no times')
}
function label(d: DateValue): string {
  const parts = [longFmt.value.format(d.toDate(tz.value))]
  if (d.toString() === todayIso.value) parts.push(__('today'))
  if (closed(d)) parts.push(reason(d))
  else if (available.value) parts.push(__('available'))
  return parts.join(', ')
}

// Weekday initials are shown; the full names are read. A known Monday (5 January 2026) is the anchor.
const weekdayFmt = computed(() => new DateFormatter(loc.value, { weekday: 'long', timeZone: 'UTC' }))
const fullWeekdays = computed(() =>
  Array.from({ length: 7 }, (_, i) => {
    const offset = (props.weekStartsOn + 6 + i) % 7
    return weekdayFmt.value.format(new Date(Date.UTC(2026, 0, 5 + offset)))
  }),
)

const calendarLabel = computed(() => props.ariaLabel || __('Calendar'))
const cell = computed(() => (touch.value ? 'h-11 min-w-11' : 'h-9 min-w-9 [@media(pointer:coarse)]:h-11 [@media(pointer:coarse)]:min-w-11'))
const navBtn = computed(() => (touch.value ? 'size-11' : 'size-9 [@media(pointer:coarse)]:size-11'))
</script>

<template>
  <CalendarRoot
    ref="rootRef"
    v-slot="{ weekDays, grid }"
    v-bind="$attrs"
    @keydown.capture="onPageKey"
    :model-value="selected"
    :placeholder="placeholder"
    :locale="loc"
    :week-starts-on="weekStartsOn"
    :min-value="minV"
    :max-value="maxV"
    :is-date-disabled="blocked"
    :disabled="disabled"
    :prevent-deselect="true"
    :fixed-weeks="fixedWeeks"
    :calendar-label="calendarLabel"
    :aria-busy="loading ? 'true' : undefined"
    class="ui-calendar w-full select-none text-ink"
    @update:model-value="onSelect"
    @update:placeholder="onPlaceholder"
  >
    <CalendarHeader class="mb-2 flex items-center justify-between gap-2">
      <CalendarHeading class="min-w-0 truncate text-md font-semibold text-ink" />
      <div class="flex shrink-0 items-center gap-1">
        <CalendarPrev
          class="inline-flex items-center justify-center rounded-control text-ink-2 transition-colors duration-micro hover:bg-sunk hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
          :class="navBtn"
          :aria-label="__('Previous month')"
          ><span class="lucide-chevron-left size-5 rtl:rotate-180" aria-hidden="true"></span
        ></CalendarPrev>
        <CalendarNext
          class="inline-flex items-center justify-center rounded-control text-ink-2 transition-colors duration-micro hover:bg-sunk hover:text-ink disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
          :class="navBtn"
          :aria-label="__('Next month')"
          ><span class="lucide-chevron-right size-5 rtl:rotate-180" aria-hidden="true"></span
        ></CalendarNext>
      </div>
    </CalendarHeader>
    <p class="sr-only" aria-live="polite" aria-atomic="true" data-testid="calendar-month-live">{{ monthLine }}</p>
    <div v-for="m in grid" :key="m.value.toString()">
      <CalendarGrid class="w-full table-fixed border-separate border-spacing-1" :class="loading ? 'opacity-50' : ''">
        <CalendarGridHead>
          <CalendarGridRow>
            <CalendarHeadCell v-for="(day, i) in weekDays" :key="i" class="pb-1 text-center text-xs font-normal text-ink-2">
              <span aria-hidden="true">{{ day }}</span><span class="sr-only">{{ fullWeekdays[i] }}</span>
            </CalendarHeadCell>
          </CalendarGridRow>
        </CalendarGridHead>
        <CalendarGridBody>
          <CalendarGridRow v-for="(week, wi) in m.rows" :key="wi">
            <CalendarCell v-for="d in week" :key="d.toString()" :date="d" class="p-0 text-center">
              <CalendarCellTrigger
                :day="d"
                :month="m.value"
                :aria-label="label(d)"
                class="ui-cal-day relative mx-auto flex w-full items-center justify-center rounded-control border text-sm tabular-nums transition-colors duration-micro data-[outside-view]:invisible"
                :class="[
                  cell,
                  closed(d)
                    ? 'cursor-default border-transparent font-normal text-ink-2'
                    : 'cursor-pointer border-line bg-paper-2 font-semibold text-ink hover:border-edge',
                  'data-[selected]:border-accent data-[selected]:bg-accent data-[selected]:text-accent-ink',
                ]"
              >
                <span :class="d.toString() === todayIso ? 'underline decoration-2 underline-offset-4' : ''">
                  <slot name="day" :date="d.toString()" :available="!closed(d)">{{ d.day }}</slot>
                </span>
              </CalendarCellTrigger>
            </CalendarCell>
          </CalendarGridRow>
        </CalendarGridBody>
      </CalendarGrid>
    </div>
    <slot name="footer" />
  </CalendarRoot>
</template>
