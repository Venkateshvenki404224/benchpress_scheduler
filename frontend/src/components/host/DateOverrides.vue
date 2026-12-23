<script setup lang="ts">
// Date overrides (ux spec 44 section 6.3, T-34): close a date or a range, or give it different hours. Each row shows
// the date or range, "Closed all day" (a switch) or its hours, and "Remove override for {0}". "Add a date override"
// opens a UiPopover with UiCalendar, "Several days in a row", "Closed all day", start and end, and "Add". Value is the
// API shape [{date, date_to?, is_unavailable, start, end}]. Removing a row asks nothing: nothing changes until the
// schedule is saved (ux spec 44 section 9, "Not asked, on purpose"). Overlap between overrides is refused by the
// server on save; the page passes its message in `errorText`.
// Kit only: UiPopover, UiCalendar, UiSwitch, UiSelect, UiButton.
import { computed, ref } from 'vue'
import { UiButton, UiCalendar, UiPopover, UiSelect, UiSwitch } from '@/components/ui'
import { __, pageLocale } from '@/i18n'

export interface DateOverride {
  date: string
  date_to?: string
  is_unavailable: number | boolean
  start?: string
  end?: string
}
const props = defineProps<{ modelValue: DateOverride[]; hour12?: boolean; timeZone?: string; errorText?: string }>()
const emit = defineEmits<{ 'update:modelValue': [DateOverride[]] }>()

const open = ref(false)
const from = ref<string | null>(null)
const to = ref<string | null>(null)
const range = ref(false)
const closed = ref(true)
const start = ref('09:00')
const end = ref('13:00')

const pad = (n: number) => String(n).padStart(2, '0')
const timeFmt = computed(() => new Intl.DateTimeFormat(pageLocale(), { hour: 'numeric', minute: '2-digit', hour12: !!props.hour12, timeZone: 'UTC' }))
function tl(t: string): string {
  const [h, m] = t.split(':').map(Number)
  return timeFmt.value.format(new Date(Date.UTC(2000, 0, 1, h || 0, m || 0)))
}
const times = computed(() => {
  const o = []
  for (let m = 0; m < 24 * 60; m += 15) {
    const t = `${pad(Math.floor(m / 60))}:${pad(m % 60)}`
    o.push({ value: t, label: tl(t) })
  }
  o.push({ value: '23:59', label: tl('23:59') })
  return o
})
const norm = (t?: string) => (t || '').slice(0, 5)
function optsFor(cur?: string) {
  const c = norm(cur)
  return !c || times.value.some((o) => o.value === c) ? times.value : [...times.value, { value: c, label: tl(c) }].sort((a, b) => a.value.localeCompare(b.value))
}
function fmt(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  return new Intl.DateTimeFormat(pageLocale(), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(y, m - 1, d)))
}
const sorted = computed(() => props.modelValue.map((o, i) => ({ ...o, i })).sort((a, b) => a.date.localeCompare(b.date)))
const label = (o: DateOverride) => (o.date_to && o.date_to !== o.date ? __('{0} to {1}', [fmt(o.date), fmt(o.date_to)]) : fmt(o.date))
const backwards = (o: DateOverride) => !o.is_unavailable && !!o.start && !!o.end && norm(o.end) <= norm(o.start)

const rangeBad = computed(() => range.value && !!from.value && !!to.value && to.value < from.value)
const timesBad = computed(() => !closed.value && norm(start.value) >= norm(end.value))
const canAdd = computed(() => !!from.value && !rangeBad.value && !timesBad.value && (!range.value || !!to.value))
function reset() {
  from.value = null
  to.value = null
  range.value = false
  closed.value = true
  start.value = '09:00'
  end.value = '13:00'
}
function add() {
  if (!canAdd.value || !from.value) return
  const row: DateOverride = { date: from.value, is_unavailable: closed.value ? 1 : 0 }
  if (range.value && to.value && to.value !== from.value) row.date_to = to.value
  if (!closed.value) {
    row.start = norm(start.value)
    row.end = norm(end.value)
  }
  emit('update:modelValue', [...props.modelValue, row])
  open.value = false
  reset()
}
function remove(i: number) {
  emit('update:modelValue', props.modelValue.filter((_, k) => k !== i))
}
function set(i: number, k: 'start' | 'end', v: any) {
  emit('update:modelValue', props.modelValue.map((o, n) => (n === i ? { ...o, [k]: norm(String(v)) } : o)))
}
function setClosed(i: number, on: boolean) {
  emit(
    'update:modelValue',
    props.modelValue.map((o, n) => (n === i ? (on ? { date: o.date, date_to: o.date_to, is_unavailable: 1 } : { ...o, is_unavailable: 0, start: o.start || '09:00', end: o.end || '13:00' }) : o)),
  )
}
</script>

<template>
  <div class="grid gap-4" data-testid="date-overrides">
    <p v-if="!modelValue.length" class="text-sm text-ink-2" data-testid="no-overrides">
      {{ __('No date overrides. Add one to close a day, such as a holiday, or to change your hours for a day or a range.') }}
    </p>
    <ul v-else class="divide-y divide-line border-y border-line">
      <li v-for="o in sorted" :key="o.i" class="grid gap-2 py-3" data-testid="override-row">
        <div class="flex items-start justify-between gap-2">
          <span class="pt-1.5 text-sm font-medium tabular-nums text-ink" data-testid="override-date">{{ label(o) }}</span>
          <UiButton variant="quiet" icon="lucide-x" :aria-label="__('Remove override for {0}', [label(o)])" data-testid="override-remove" @click="remove(o.i)" />
        </div>
        <UiSwitch :model-value="!!o.is_unavailable" :label="__('Closed all day')" data-testid="override-closed" @update:model-value="setClosed(o.i, !!$event)" />
        <div v-if="!o.is_unavailable" class="flex flex-wrap items-start gap-2">
          <UiSelect :model-value="norm(o.start)" :options="optsFor(o.start)" class="w-32" :aria-label="__('Start on {0}', [label(o)])" data-testid="override-start" @update:model-value="set(o.i, 'start', $event)" />
          <span class="flex min-h-9 items-center text-sm text-ink-2 [@media(pointer:coarse)]:min-h-11">{{ __('to') }}</span>
          <UiSelect
            :model-value="norm(o.end)"
            :options="optsFor(o.end)"
            class="w-32"
            :aria-label="__('End on {0}', [label(o)])"
            :error="backwards(o) ? __('The end time must be after the start time.') : undefined"
            data-testid="override-end"
            @update:model-value="set(o.i, 'end', $event)"
          />
        </div>
      </li>
    </ul>

    <div>
      <UiPopover v-model:open="open" :title="__('Add a date override')" sheet @update:open="(v: boolean) => !v && reset()">
        <template #trigger>
          <UiButton icon="lucide-calendar-plus" class="whitespace-nowrap" :label="__('Add a date override')" data-testid="override-add" />
        </template>
        <div class="grid gap-3" data-testid="override-form">
          <UiSwitch v-model="range" :label="__('Several days in a row')" data-testid="override-range" />
          <p class="text-sm font-medium text-ink">{{ range ? __('First day') : __('Day') }}</p>
          <UiCalendar v-model="from" :time-zone="timeZone" :aria-label="__('Pick the day')" />
          <template v-if="range">
            <p class="text-sm font-medium text-ink">{{ __('Last day') }}</p>
            <UiCalendar v-model="to" :time-zone="timeZone" :min-value="from || undefined" :aria-label="__('Pick the last day')" />
          </template>
          <UiSwitch v-model="closed" :label="__('Closed all day')" data-testid="override-new-closed" />
          <div v-if="!closed" class="flex flex-wrap items-start gap-2">
            <UiSelect
              v-model="start"
              :options="times"
              class="w-32"
              :aria-label="__('Start time')"
              data-testid="override-new-start"
            />
            <span class="flex min-h-9 items-center text-sm text-ink-2 [@media(pointer:coarse)]:min-h-11">{{ __('to') }}</span>
            <UiSelect
              v-model="end"
              :options="times"
              class="w-32"
              :aria-label="__('End time')"
              :error="timesBad ? __('The end time must be after the start time.') : undefined"
              data-testid="override-new-end"
            />
          </div>
          <p v-if="rangeBad" class="text-sm font-medium text-danger" role="alert">{{ __('The last day is before the first day.') }}</p>
          <!-- M13 (CEO-R, T-51): the popover is capped at the viewport and scrolls inside; the action row is pinned to
               its bottom edge (sticky, on the panel's own surface; the negative inset cancels the panel padding, which sticky
               positioning keeps clear), so Add is always on screen at 1366 x 768. -->
          <div class="sticky -bottom-4 -mx-4 -mb-4 border-t border-line bg-paper-2 px-4 pb-4 pt-3 max-sm:-bottom-5 max-sm:-mx-5 max-sm:-mb-5 max-sm:px-5 max-sm:pb-5" data-testid="override-actions">
            <UiButton variant="primary" class="w-full" :label="__('Add')" :disabled="!canAdd" data-testid="override-apply" @click="add" />
          </div>
        </div>
      </UiPopover>
    </div>
    <p v-if="errorText" role="alert" class="text-sm font-medium text-danger" data-testid="override-error">{{ errorText }}</p>
  </div>
</template>
