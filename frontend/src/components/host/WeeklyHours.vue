<script setup lang="ts">
// Weekly hours editor: one row per weekday with a switch, one or more ranges (15-minute UiSelect options) and
// "Copy to" (popover with day checkboxes). Value is the API shape [{day, start: 'HH:MM', end: 'HH:MM'}].
// Overlap and start >= end are refused by the server, which names the day; `errorDay` marks that row.
import { computed, ref } from 'vue'
import { UiCheckbox, UiPopover, UiSelect, UiSwitch } from '@/components/ui'
import { __ } from '@/i18n'

export interface HourRange {
  day: string
  start: string
  end: string
}
const props = defineProps<{ modelValue: HourRange[]; hour12?: boolean; weekStart?: string; errorDay?: string }>()
const emit = defineEmits<{ 'update:modelValue': [HourRange[]] }>()

const ALL = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const dayLabel = (d: string) => __(d)
const days = computed(() => {
  const i = ALL.indexOf(props.weekStart || 'Monday')
  return i > 0 ? [...ALL.slice(i), ...ALL.slice(0, i)] : ALL
})

const pad = (n: number) => String(n).padStart(2, '0')
function label(t: string): string {
  const [h, m] = t.split(':').map(Number)
  if (!props.hour12) return `${pad(h)}:${pad(m)}`
  return `${h % 12 || 12}:${pad(m)} ${h < 12 ? 'AM' : 'PM'}`
}
const options = computed(() => {
  const o = []
  for (let m = 0; m < 24 * 60; m += 15) {
    const t = `${pad(Math.floor(m / 60))}:${pad(m % 60)}`
    o.push({ value: t, label: label(t) })
  }
  o.push({ value: '23:59', label: label('23:59') })
  return o
})
// Existing values may not be on the 15-minute grid (e.g. 09:10:00 from the server): keep them selectable.
const norm = (t: string) => (t || '').slice(0, 5)
function optsFor(cur: string) {
  const c = norm(cur)
  return options.value.some((o) => o.value === c) ? options.value : [...options.value, { value: c, label: label(c) }].sort((a, b) => a.value.localeCompare(b.value))
}

const rangesOf = (d: string) => props.modelValue.map((r, i) => ({ ...r, i })).filter((r) => r.day === d).sort((a, b) => norm(a.start).localeCompare(norm(b.start)))
function commit(list: HourRange[]) {
  emit('update:modelValue', list.map((r) => ({ day: r.day, start: norm(r.start), end: norm(r.end) })))
}
function setDay(d: string, on: boolean) {
  if (on) commit([...props.modelValue, { day: d, start: '09:00', end: '17:00' }])
  else commit(props.modelValue.filter((r) => r.day !== d))
}
function addRange(d: string) {
  const rs = rangesOf(d)
  const last = rs.length ? norm(rs[rs.length - 1].end) : '09:00'
  const h = Math.min(Number(last.slice(0, 2)) + 1, 22)
  commit([...props.modelValue, { day: d, start: `${pad(h)}:00`, end: `${pad(Math.min(h + 1, 23))}:${h + 1 > 23 ? '59' : '00'}` }])
}
function remove(i: number) {
  commit(props.modelValue.filter((_, k) => k !== i))
}
function set(i: number, key: 'start' | 'end', v: string | number | null) {
  commit(props.modelValue.map((r, k) => (k === i ? { ...r, [key]: String(v) } : r)))
}
const copyOpen = ref<string | null>(null)
const copyTo = ref<string[]>([])
function openCopy(d: string, o: boolean) {
  copyOpen.value = o ? d : null
  copyTo.value = []
}
function applyCopy(d: string) {
  const src = props.modelValue.filter((r) => r.day === d)
  const rest = props.modelValue.filter((r) => !copyTo.value.includes(r.day))
  commit([...rest, ...copyTo.value.flatMap((t) => src.map((r) => ({ ...r, day: t })))])
  copyOpen.value = null
}
const toggleTarget = (d: string, on: boolean | 'indeterminate') => {
  copyTo.value = on === true ? [...copyTo.value, d] : copyTo.value.filter((x) => x !== d)
}
</script>

<template>
  <ul class="divide-y divide-line rounded-md border border-line" data-testid="weekly-hours">
    <li
      v-for="d in days"
      :key="d"
      class="flex flex-col gap-2 p-3 sm:flex-row sm:items-start sm:gap-4"
      :class="errorDay === d ? 'bg-bc-danger-bg' : ''"
      :data-testid="'day-' + d"
    >
      <div class="w-40 shrink-0">
        <UiSwitch :model-value="rangesOf(d).length > 0" :label="dayLabel(d)" :data-testid="'day-switch-' + d" @update:model-value="setDay(d, $event)" />
      </div>
      <div class="min-w-0 flex-1">
        <p v-if="!rangesOf(d).length" class="flex min-h-11 items-center text-sm text-ink-muted">{{ __('Unavailable') }}</p>
        <div v-for="r in rangesOf(d)" :key="r.i" class="mb-2 flex flex-wrap items-center gap-2" :data-testid="'range-' + d">
          <UiSelect :model-value="norm(r.start)" :options="optsFor(r.start)" size="touch" class="w-32" :aria-label="__('{0} start', [dayLabel(d)])" data-testid="range-start" @update:model-value="set(r.i, 'start', $event)" />
          <span class="text-ink-muted" aria-hidden="true">-</span>
          <UiSelect :model-value="norm(r.end)" :options="optsFor(r.end)" size="touch" class="w-32" :aria-label="__('{0} end', [dayLabel(d)])" data-testid="range-end" @update:model-value="set(r.i, 'end', $event)" />
          <button type="button" class="btn btn-outline btn-sm min-h-11 min-w-11" :aria-label="__('Remove range on {0}', [dayLabel(d)])" data-testid="range-remove" @click="remove(r.i)">
            <span class="lucide-trash-2 size-4" aria-hidden="true"></span>
          </button>
        </div>
      </div>
      <div v-if="rangesOf(d).length" class="flex shrink-0 items-center gap-1">
        <button type="button" class="btn btn-outline btn-sm min-h-11" :aria-label="__('Add a range on {0}', [dayLabel(d)])" data-testid="range-add" @click="addRange(d)">
          <span class="lucide-plus size-4" aria-hidden="true"></span>
        </button>
        <UiPopover :open="copyOpen === d" :title="__('Copy {0} to', [dayLabel(d)])" align="end" @update:open="openCopy(d, $event)">
          <template #trigger>
            <button type="button" class="btn btn-outline btn-sm min-h-11" :aria-label="__('Copy {0} to other days', [dayLabel(d)])" data-testid="range-copy">
              <span class="lucide-copy size-4" aria-hidden="true"></span>
            </button>
          </template>
          <div class="grid gap-1 p-3">
            <UiCheckbox v-for="t in ALL.filter((x) => x !== d)" :key="t" :model-value="copyTo.includes(t)" :label="dayLabel(t)" :data-testid="'copy-to-' + t" @update:model-value="toggleTarget(t, $event)" />
            <button type="button" class="btn btn-primary btn-sm mt-2 min-h-11" :disabled="!copyTo.length" data-testid="copy-apply" @click="applyCopy(d)">{{ __('Apply') }}</button>
          </div>
        </UiPopover>
      </div>
    </li>
  </ul>
</template>
