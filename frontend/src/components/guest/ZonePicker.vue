<script setup lang="ts">
// The time zone row beside the times (owner fe2, T-31; ux spec 44 §4.1 item 4): the detected zone
// ("Asia/Kolkata (GMT+5:30)") with "Change" (a quiet UiButton) at the end of that line, and the 12h/24h toggle
// (UiToggleGroup, segmented) on its own line below. Change swaps the row for a searchable list (UiCombobox) and a Cancel button. Both
// only change what is shown; no server call.
//   <ZonePicker :tz="bk.tz" :hour12="bk.hour12" @update:tz="bk.setZone" @update:hour12="bk.setHour12" />
// Escape while searching closes the search and gives the focus back to Change; it never reaches the page, so in an
// embedding frame it does not close the popup (BookingPage only posts 'benchpress:close' for an Escape nobody took).
import { computed, defineAsyncComponent, nextTick, ref } from 'vue'
import type { ComponentPublicInstance } from 'vue'
import { UiButton, UiToggleGroup } from '@/components/ui'
import type { UiComboOption } from '@/components/ui'
import { __ } from '@/i18n'
import { zoneAbbr, zoneText } from '@/stores/booking'
import { canonicalZone, LEGACY_ZONES, ZONE_WORDS } from '@/lib/zones'

// P-08: the searchable list is fetched when the visitor reaches for Change (pointer over it, focus, touch), not with
// the booking page: most visitors never open it.
const loadCombobox = () => import('@/components/ui/UiCombobox.vue')
const UiCombobox = defineAsyncComponent(loadCombobox)

const props = defineProps<{ tz: string; hour12: boolean }>()
const emit = defineEmits<{ 'update:tz': [string]; 'update:hour12': [boolean] }>()

const editing = ref(false)
const changeBtn = ref<ComponentPublicInstance | null>(null)
const box = ref<HTMLElement | null>(null)

// Browsers list old IANA names (Asia/Calcutta): the list holds the current names only (lib/zones.ts), and a search
// also matches the old name and the country (Calcutta, India), without showing them.
const shown = (n: string) => n.replace(/_/g, ' ')
const norm = (s: string) => s.toLowerCase().replace(/[_\s]+/g, ' ').trim()

let cache: UiComboOption[] | null = null
function zones(): UiComboOption[] {
  let names: string[] = []
  try {
    names = (Intl as unknown as { supportedValuesOf: (k: string) => string[] }).supportedValuesOf('timeZone')
  } catch {
    names = []
  }
  if (!names.length) names = ['UTC', 'Europe/London', 'Europe/Paris', 'America/New_York', 'America/Los_Angeles', 'Asia/Kolkata', 'Asia/Dubai', 'Asia/Singapore', 'Australia/Sydney']
  names = names.map(canonicalZone)
  if (!names.includes('UTC')) names = ['UTC', ...names]
  const tz = canonicalZone(props.tz)
  if (!names.includes(tz)) names = [tz, ...names]
  const old = Object.fromEntries(Object.entries(LEGACY_ZONES).map(([o, n]) => [n, o]))
  const sorted = [...new Set(names)].sort((a, b) => (a === 'UTC' ? -1 : b === 'UTC' ? 1 : a.localeCompare(b)))
  return sorted.map((n) => ({
    value: n,
    label: shown(n),
    hint: zoneAbbr(n),
    keywords: [ZONE_WORDS[n], old[n], n].filter(Boolean).join(' '),
  }))
}
const options = computed(() => (editing.value ? (cache ||= zones()) : []))
const filter = (o: UiComboOption, q: string) => {
  const needle = norm(q)
  return [o.label, o.hint, o.keywords, String(o.value)].some((t) => !!t && norm(t).includes(needle))
}

const current = computed(() => zoneText(props.tz))
const clock = computed(() => (props.hour12 ? '12' : '24'))
const clockOptions = computed(() => [
  { value: '12', label: __('12h'), ariaLabel: __('12h, 12 hour clock'), testid: 'clock-12' },
  { value: '24', label: __('24h'), ariaLabel: __('24h, 24 hour clock'), testid: 'clock-24' },
])

// Keys pressed after Change and before the list is on screen are kept and handed to the search box, so a visitor
// who starts typing at once loses nothing.
let typed = ''
function early(e: KeyboardEvent) {
  if (e.target !== box.value || e.ctrlKey || e.metaKey || e.altKey) return
  if (e.key === 'Backspace') typed = typed.slice(0, -1)
  else if (e.key.length === 1) typed += e.key
  else return
  e.preventDefault()
}
const frame = () => new Promise<void>((r) => (typeof requestAnimationFrame === 'function' ? requestAnimationFrame(() => r()) : setTimeout(r, 16)))
/** Puts the kept keys into the search box once the list has settled (it writes the chosen zone into it on mount). */
async function handOver(input: HTMLInputElement) {
  input.focus()
  if (!typed) return
  for (let i = 0; i < 3; i++) await frame()
  if (!editing.value || !input.isConnected) return
  input.value = typed
  typed = ''
  input.dispatchEvent(new Event('input', { bubbles: true }))
}
async function open() {
  typed = ''
  editing.value = true
  await nextTick()
  // Focus at once: the search box when the list is already here, else the row, so Escape closes it and typing is
  // kept while the list is on its way.
  const now = box.value?.querySelector('input')
  if (now) return now.focus()
  box.value?.focus()
  await loadCombobox().catch(() => null)
  for (let i = 0; i < 40 && editing.value; i++) {
    await nextTick()
    const input = box.value?.querySelector('input')
    if (input) return handOver(input)
    await new Promise((r) => setTimeout(r, 25))
  }
}
async function close() {
  editing.value = false
  typed = ''
  await nextTick()
  ;(changeBtn.value?.$el as HTMLElement | undefined)?.focus?.()
}
function pick(v: string | number | null) {
  if (typeof v === 'string' && v) emit('update:tz', v)
  void close()
}
function onFormat(v: string | string[]) {
  if (v === '12' || v === '24') emit('update:hour12', v === '12')
}
</script>

<template>
  <div data-testid="zone-picker">
    <!-- T-51 (finish review, booking 1): Change stays at the end of the zone line it changes at every width; the
         clock toggle has its own line below, so it never reads as what Change changes. -->
    <div v-if="!editing" class="flex flex-col items-start gap-1 text-sm">
      <div class="flex w-full min-w-0 items-center gap-x-2">
        <span class="lucide-globe size-4 shrink-0 text-ink-2" aria-hidden="true"></span>
        <p class="min-w-0 flex-1 break-words text-ink-2" data-testid="zone-line">
          <span class="visually-hidden">{{ __('Times in') }} </span>{{ current }}
        </p>
        <UiButton
          ref="changeBtn"
          variant="quiet"
          size="touch"
          class="-me-2 shrink-0 px-2 text-sm"
          :aria-label="__('Change time zone')"
          data-testid="zone-change"
          @pointerenter="loadCombobox"
          @focus="loadCombobox"
          @touchstart.passive="loadCombobox"
          @click="open"
          >{{ __('Change') }}</UiButton
        >
      </div>
      <UiToggleGroup
        :model-value="clock"
        :options="clockOptions"
        :label="__('Clock format')"
        size="touch"
        @update:model-value="onFormat"
      />
    </div>
    <div v-else ref="box" tabindex="-1" class="flex flex-wrap items-start gap-2 outline-none" @keydown.esc.stop.prevent="close" @keydown="early">
      <!-- T-33: in a narrow times column (the 960 px page and inline embed) the search box takes the whole row and
           Cancel wraps below it, so the zone name stays readable. -->
      <div class="min-w-0 flex-1 basis-56">
        <UiCombobox
          :model-value="canonicalZone(tz)"
          :options="options"
          :filter="filter"
          :placeholder="__('Search time zones')"
          :aria-label="__('Time zone')"
          size="lg"
          data-testid="zone-search"
          @update:model-value="pick"
        />
      </div>
      <UiButton size="touch" :label="__('Cancel')" data-testid="zone-cancel" @click="close" />
    </div>
  </div>
</template>
