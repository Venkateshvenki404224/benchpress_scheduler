<script setup lang="ts">
// One row: globe, "Asia/Kolkata (IST)", Change, and a small 12/24 hour toggle (reka-ui ToggleGroup). Change swaps the
// row for a searchable list (UiCombobox). Both only change what is shown; no server call.
import { computed, defineAsyncComponent, nextTick, ref } from 'vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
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
const changeBtn = ref<HTMLButtonElement | null>(null)
const box = ref<HTMLElement | null>(null)

// Browsers list old IANA names (Asia/Calcutta): the list holds the current names only (lib/zones.ts), and a search
// also matches the old name and the country (Calcutta, India), without showing them.
const shown = (n: string) => n.replace(/_/g, ' ')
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
    if (input) {
      input.focus()
      if (typed) {
        input.value = typed
        input.dispatchEvent(new Event('input', { bubbles: true }))
        typed = ''
      }
      return
    }
    await new Promise((r) => setTimeout(r, 25))
  }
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
      <button ref="changeBtn" type="button" class="btn btn-link -mx-1 min-h-11 shrink-0 px-1 text-sm lg:min-h-8" data-testid="zone-change" @pointerenter="loadCombobox" @focus="loadCombobox" @touchstart.passive="loadCombobox" @click="open">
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
    <div v-else ref="box" tabindex="-1" class="flex items-start gap-2 outline-none" @keydown.esc.stop="close" @keydown="early">
      <div class="min-w-0 flex-1">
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
      <button type="button" class="btn btn-outline min-h-11" @click="close">{{ __('Cancel') }}</button>
    </div>
  </div>
</template>
