<script setup lang="ts">
// One row: globe, "Asia/Kolkata (IST)", Change, and a small 12/24 hour toggle (reka-ui ToggleGroup). Change swaps the
// row for a searchable list (UiCombobox). Both only change what is shown; no server call.
import { computed, nextTick, ref } from 'vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { UiCombobox, type UiComboOption } from '@/components/ui'
import { __ } from '@/i18n'
import { zoneAbbr, zoneText } from '@/stores/booking'

const props = defineProps<{ tz: string; hour12: boolean }>()
const emit = defineEmits<{ 'update:tz': [string]; 'update:hour12': [boolean] }>()

const editing = ref(false)
const changeBtn = ref<HTMLButtonElement | null>(null)
const box = ref<HTMLElement | null>(null)

// Browsers list the old IANA name (Asia/Calcutta); show the current one and let people search for the city they know.
const CANON: Record<string, string> = {
  'Asia/Calcutta': 'Asia/Kolkata',
  'Asia/Saigon': 'Asia/Ho_Chi_Minh',
  'Asia/Rangoon': 'Asia/Yangon',
  'Asia/Katmandu': 'Asia/Kathmandu',
  'Europe/Kiev': 'Europe/Kyiv',
  'America/Buenos_Aires': 'America/Argentina/Buenos_Aires',
  'Pacific/Ponape': 'Pacific/Pohnpei',
}
const NAMES: Record<string, string> = {
  'Asia/Calcutta': 'India',
  'Asia/Saigon': 'Vietnam',
  'Asia/Rangoon': 'Myanmar',
  'Asia/Katmandu': 'Nepal',
  'Europe/Kiev': 'Ukraine',
  'America/Buenos_Aires': 'Argentina',
  'Pacific/Ponape': 'Micronesia',
}
const shown = (n: string) => (CANON[n] || n).replace(/_/g, ' ')
const norm = (s: string) => s.toLowerCase().replace(/[_\s]+/g, ' ').trim()

let cache: UiComboOption[] | null = null
function zones(): UiComboOption[] {
  let names: string[] = []
  try {
    names = (Intl as any).supportedValuesOf('timeZone') as string[]
  } catch {
    names = []
  }
  if (!names.length) names = ['UTC', 'Europe/London', 'Europe/Paris', 'America/New_York', 'America/Los_Angeles', 'Asia/Kolkata', 'Asia/Dubai', 'Asia/Singapore', 'Australia/Sydney']
  if (!names.includes('UTC')) names = ['UTC', ...names]
  if (!names.includes(props.tz)) names = [props.tz, ...names]
  return names.map((n) => ({
    value: n,
    label: shown(n),
    // The hint carries the abbreviation, the country for old aliases and BOTH spellings, so New_York and New York match.
    hint: [zoneAbbr(n), NAMES[n], n].filter(Boolean).join(' · '),
  }))
}
const options = computed(() => (editing.value ? (cache ||= zones()) : []))
const filter = (o: UiComboOption, q: string) => {
  const needle = norm(q)
  return norm(o.label).includes(needle) || norm(o.hint || '').includes(needle) || norm(String(o.value)).includes(needle)
}

const current = computed(() => zoneText(props.tz))

async function open() {
  editing.value = true
  await nextTick()
  box.value?.querySelector('input')?.focus()
}
async function close() {
  editing.value = false
  await nextTick()
  changeBtn.value?.focus()
}
function pick(v: string | number | null) {
  if (typeof v === 'string' && v) emit('update:tz', v)
  void close()
}
function onFormat(v: unknown) {
  // ToggleGroup single mode reports undefined when the pressed item is pressed again: keep the current one.
  if (v === '12' || v === '24') emit('update:hour12', v === '12')
}
</script>

<template>
  <div data-testid="zone-picker">
    <div v-if="!editing" class="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0 text-sm">
      <span class="lucide-globe size-4 shrink-0 text-ink-faint" aria-hidden="true"></span>
      <p class="min-w-0 flex-1 basis-[11rem] break-words text-ink-muted" :title="current" data-testid="zone-line">
        <span class="sr-only">{{ __('Times shown in') }} </span>{{ current }}
      </p>
      <button ref="changeBtn" type="button" class="btn btn-link -mx-1 min-h-11 shrink-0 px-1 text-sm lg:min-h-8" data-testid="zone-change" @click="open">
        {{ __('Change') }}
      </button>
      <ToggleGroupRoot
        type="single"
        :model-value="hour12 ? '12' : '24'"
        :aria-label="__('Clock format')"
        class="ml-auto inline-flex shrink-0 overflow-hidden rounded-md border border-line text-xs font-semibold"
        @update:model-value="onFormat"
      >
        <ToggleGroupItem
          v-for="f in ['12', '24']"
          :key="f"
          :value="f"
          class="min-h-11 min-w-11 px-2 tabular-nums focus-visible:outline focus-visible:outline-2 lg:min-h-7 lg:min-w-8"
          :class="(f === '12') === hour12 ? 'bg-primary text-primary-fg' : 'bg-surface text-ink-muted hover:bg-subtle'"
          :data-testid="'clock-' + f"
          >{{ f }}h</ToggleGroupItem
        >
      </ToggleGroupRoot>
    </div>
    <div v-else ref="box" class="flex items-start gap-2" @keydown.esc.stop="close">
      <div class="min-w-0 flex-1">
        <UiCombobox
          :model-value="tz"
          :options="options"
          :filter="filter"
          :placeholder="__('Search time zones')"
          :aria-label="__('Time zone')"
          size="lg"
          data-testid="zone-search"
          @update:model-value="pick"
        />
      </div>
      <button type="button" class="btn btn-outline min-h-11" @click="close">{{ __('Cancel') }}</button>
    </div>
  </div>
</template>
