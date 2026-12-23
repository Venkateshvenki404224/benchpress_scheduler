<script setup lang="ts">
// Weekly hours editor (ux spec 44 section 6.3, T-34): one row per weekday from the workspace's week start. Each row
// has the day's switch (named "{0} available"), the day name, and either "Unavailable" or its ranges: a start and an
// end UiSelect on a 15-minute grid with "to" between them and a "Remove range" icon button; then "Add a range" and
// "Copy {0} to other days" (a UiPopover with day checkboxes and Apply). Value is the API shape
// [{day, start: 'HH:MM', end: 'HH:MM'}]. A range that ends before it starts says so on its end time (UiSelect error,
// tied with aria-describedby). Overlaps are refused by the server, which names the day; `errorDay` marks that row.
// Kit only: UiSwitch, UiSelect, UiButton, UiPopover, UiCheckbox.
import { computed, ref } from 'vue'
import { UiButton, UiCheckbox, UiPopover, UiSelect, UiSwitch } from '@/components/ui'
import { __, pageLocale } from '@/i18n'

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
// Times are written by Intl in the page's locale (pageLocale()); the host's own 12 or 24 hour choice wins.
const timeFmt = computed(() => new Intl.DateTimeFormat(pageLocale(), { hour: 'numeric', minute: '2-digit', hour12: !!props.hour12, timeZone: 'UTC' }))
function label(t: string): string {
  const [h, m] = t.split(':').map(Number)
  return timeFmt.value.format(new Date(Date.UTC(2000, 0, 1, h || 0, m || 0)))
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
const backwards = (r: HourRange) => !!r.start && !!r.end && norm(r.end) <= norm(r.start)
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
  <ul class="divide-y divide-line" data-testid="weekly-hours">
    <li
      v-for="d in days"
      :key="d"
      class="grid min-h-14 grid-cols-[minmax(0,1fr)_auto] items-start gap-x-4 gap-y-2 py-2.5 sm:flex sm:flex-wrap"
      :class="errorDay === d ? '-mx-3 rounded-control bg-danger-soft px-3' : ''"
      :data-invalid="errorDay === d ? '' : undefined"
      :data-testid="'day-' + d"
    >
      <div class="col-start-1 row-start-1 shrink-0 sm:w-36">
        <UiSwitch
          :model-value="rangesOf(d).length > 0"
          :label="dayLabel(d)"
          :aria-label="__('{0} available', [dayLabel(d)])"
          :data-testid="'day-switch-' + d"
          @update:model-value="setDay(d, $event)"
        />
      </div>

      <!-- Below 640 px the ranges take their own line under the day; an off day keeps "Unavailable" beside it. -->
      <div class="grid min-w-0 gap-2" :class="rangesOf(d).length ? 'max-sm:col-span-2 max-sm:row-start-2' : 'max-sm:col-start-2 max-sm:row-start-1'">
        <p v-if="!rangesOf(d).length" class="flex min-h-9 items-center text-sm text-ink-2 [@media(pointer:coarse)]:min-h-11">{{ __('Unavailable') }}</p>
        <div v-for="r in rangesOf(d)" :key="r.i" class="flex flex-wrap items-start gap-2" :data-testid="'range-' + d">
          <UiSelect
            :model-value="norm(r.start)"
            :options="optsFor(r.start)"
            class="w-28 sm:w-32"
            :aria-label="__('{0} start', [dayLabel(d)])"
            data-testid="range-start"
            @update:model-value="set(r.i, 'start', $event)"
          />
          <span class="flex min-h-9 items-center text-sm text-ink-2 [@media(pointer:coarse)]:min-h-11">{{ __('to') }}</span>
          <UiSelect
            :model-value="norm(r.end)"
            :options="optsFor(r.end)"
            class="w-28 sm:w-32"
            :aria-label="__('{0} end', [dayLabel(d)])"
            :error="backwards(r) ? __('The end time must be after the start time.') : undefined"
            data-testid="range-end"
            @update:model-value="set(r.i, 'end', $event)"
          />
          <UiButton variant="quiet" icon="lucide-x" class="text-ink-2 hover:text-accent-text" :aria-label="__('Remove range on {0}', [dayLabel(d)])" data-testid="range-remove" @click="remove(r.i)" />
        </div>
      </div>

      <!-- R1-07: the row's icon buttons are ink-2, the accent only on hover (DESIGN.md: the accent fills the primary
           action and the picked day and time); the per-range Remove above matches. -->
      <div v-if="rangesOf(d).length" class="col-start-2 row-start-1 flex shrink-0 items-center gap-1">
        <UiButton variant="quiet" icon="lucide-plus" class="text-ink-2 hover:text-accent-text" :aria-label="__('Add a range on {0}', [dayLabel(d)])" data-testid="range-add" @click="addRange(d)" />
        <UiPopover :open="copyOpen === d" :title="__('Copy {0} to', [dayLabel(d)])" align="end" @update:open="openCopy(d, $event)">
          <template #trigger>
            <UiButton variant="quiet" icon="lucide-copy" class="text-ink-2 hover:text-accent-text" :aria-label="__('Copy {0} to other days', [dayLabel(d)])" data-testid="range-copy" />
          </template>
          <div class="grid w-56 gap-1">
            <p class="pb-1 text-sm font-medium text-ink">{{ __('Copy {0} to', [dayLabel(d)]) }}</p>
            <UiCheckbox
              v-for="t in ALL.filter((x) => x !== d)"
              :key="t"
              :model-value="copyTo.includes(t)"
              :label="dayLabel(t)"
              :data-testid="'copy-to-' + t"
              @update:model-value="toggleTarget(t, $event)"
            />
            <UiButton variant="primary" class="mt-3" :label="__('Apply')" :disabled="!copyTo.length" data-testid="copy-apply" @click="applyCopy(d)" />
          </div>
        </UiPopover>
      </div>
    </li>
  </ul>
</template>
