<script setup lang="ts">
// Date overrides (T-45): close a date or a range, or give it different hours. Add through a UiCalendar inside a
// UiPopover. Value is the API shape [{date, date_to?, is_unavailable, start, end}]. Overlap between overrides is
// refused by the server on save; the page shows its message and `errorIndex` marks the row it names.
import { computed, ref } from 'vue'
import { UiCalendar, UiPopover, UiSelect, UiSwitch } from '@/components/ui'
import { __ } from '@/i18n'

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
function tl(t: string): string {
  const [h, m] = t.split(':').map(Number)
  if (!props.hour12) return `${pad(h)}:${pad(m)}`
  return `${h % 12 || 12}:${pad(m)} ${h < 12 ? 'AM' : 'PM'}`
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
  return new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(y, m - 1, d)))
}
const sorted = computed(() => props.modelValue.map((o, i) => ({ ...o, i })).sort((a, b) => a.date.localeCompare(b.date)))
const label = (o: DateOverride) => (o.date_to && o.date_to !== o.date ? `${fmt(o.date)} - ${fmt(o.date_to)}` : fmt(o.date))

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
  <div class="grid gap-3" data-testid="date-overrides">
    <p v-if="!modelValue.length" class="text-sm text-ink-muted" data-testid="no-overrides">
      {{ __('No date overrides. Add one to close a day, such as a holiday, or to change your hours for a day or a range.') }}
    </p>
    <ul v-else class="grid gap-2">
      <li v-for="o in sorted" :key="o.i" class="grid gap-2 rounded-md border border-line p-3 sm:grid-cols-[1fr_auto] sm:items-center" data-testid="override-row">
        <div class="grid gap-2">
          <span class="text-sm font-semibold text-ink" data-testid="override-date">{{ label(o) }}</span>
          <div class="flex flex-wrap items-center gap-2">
            <UiSwitch :model-value="!!o.is_unavailable" :label="__('Closed')" data-testid="override-closed" @update:model-value="setClosed(o.i, !!$event)" />
            <template v-if="!o.is_unavailable">
              <UiSelect :model-value="norm(o.start)" :options="optsFor(o.start)" size="touch" class="w-32" :aria-label="__('Start on {0}', [label(o)])" data-testid="override-start" @update:model-value="set(o.i, 'start', $event)" />
              <span class="text-ink-muted" aria-hidden="true">-</span>
              <UiSelect :model-value="norm(o.end)" :options="optsFor(o.end)" size="touch" class="w-32" :aria-label="__('End on {0}', [label(o)])" data-testid="override-end" @update:model-value="set(o.i, 'end', $event)" />
            </template>
          </div>
        </div>
        <button type="button" class="btn btn-outline btn-sm min-h-11 min-w-11 justify-self-end" :aria-label="__('Remove override for {0}', [label(o)])" data-testid="override-remove" @click="remove(o.i)">
          <span class="lucide-trash-2 size-4" aria-hidden="true"></span>
        </button>
      </li>
    </ul>

    <div>
      <UiPopover v-model:open="open" :title="__('Add a date override')" sheet @update:open="(v: boolean) => !v && reset()">
        <template #trigger>
          <button type="button" class="btn btn-outline min-h-11" data-testid="override-add">
            <span class="lucide-calendar-plus size-4" aria-hidden="true"></span>
            {{ __('Add a date override') }}
          </button>
        </template>
        <div class="grid gap-3 p-3" data-testid="override-form">
          <UiSwitch v-model="range" :label="__('Several days in a row')" data-testid="override-range" />
          <p class="text-xs font-semibold text-ink-muted">{{ range ? __('First day') : __('Day') }}</p>
          <UiCalendar v-model="from" :time-zone="timeZone" :aria-label="__('Pick the day')" />
          <template v-if="range">
            <p class="text-xs font-semibold text-ink-muted">{{ __('Last day') }}</p>
            <UiCalendar v-model="to" :time-zone="timeZone" :min-value="from || undefined" :aria-label="__('Pick the last day')" />
          </template>
          <UiSwitch v-model="closed" :label="__('Closed all day')" data-testid="override-new-closed" />
          <div v-if="!closed" class="flex flex-wrap items-center gap-2">
            <UiSelect v-model="start" :options="times" size="touch" class="w-32" :aria-label="__('Start time')" />
            <span class="text-ink-muted" aria-hidden="true">-</span>
            <UiSelect v-model="end" :options="times" size="touch" class="w-32" :aria-label="__('End time')" />
          </div>
          <p v-if="rangeBad" class="text-sm text-bc-danger-ink" role="alert">{{ __('The last day is before the first day.') }}</p>
          <p v-if="timesBad" class="text-sm text-bc-danger-ink" role="alert">{{ __('The end time must be after the start time.') }}</p>
          <button type="button" class="btn btn-primary min-h-11" :disabled="!canAdd" data-testid="override-apply" @click="add">{{ __('Add') }}</button>
        </div>
      </UiPopover>
    </div>
    <p v-if="errorText" role="alert" class="text-sm font-semibold text-bc-danger-ink" data-testid="override-error">{{ errorText }}</p>
  </div>
</template>
