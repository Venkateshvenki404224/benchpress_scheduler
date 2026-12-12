<script setup lang="ts">
// Reschedule from the booking sheet (ux spec 44 section 6.4): a UiDialog with a month calendar (UiCalendar) and the
// free times of the chosen day as a UiListbox (one Tab stop; Up, Down, Left, Right, Home and End move; Enter or Space
// picks; each option keeps slot-<utc start>). Times come from host.get_reschedule_slots (the booking's own slot counts
// as free) and show in the host's zone and the viewer's locale. The current and the new time are written out, and the
// new one is announced in a polite status line when it is picked. Emits `pick` with the UTC start; the caller saves
// and shows a refused slot in `error` (reschedule-error).
import { computed, ref, watch } from 'vue'
import { UiButton, UiCalendar, UiDialog, UiListbox } from '@/components/ui'
import type { UiListboxOption } from '@/components/ui/UiListbox.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { api } from '@/api'
import { __ } from '@/i18n'
import { dayLabel, dayLong, fmt, hostZone, localDay, timeRange, zoneAbbr } from '@/lib/when'

const props = defineProps<{ open: boolean; uid: string; currentStart?: string; currentEnd?: string; busy?: boolean; error?: string }>()
const emit = defineEmits<{ 'update:open': [boolean]; pick: [start: string] }>()

const zone = hostZone()
const month = ref('')
const day = ref<string | null>(null)
const chosen = ref('')
const slots = ref<{ start: string }[]>([])
const loading = ref(false)
const loadError = ref<unknown>(null)

const monthOf = (iso: string) => localDay(iso).slice(0, 7)
const days = computed(() => [...new Set(slots.value.map((s) => localDay(s.start)))])
const dayTimes = computed(() => slots.value.filter((s) => localDay(s.start) === day.value))
const time = (iso: string) => fmt(iso, { hour: 'numeric', minute: '2-digit' })
const options = computed<UiListboxOption[]>(() => dayTimes.value.map((s) => ({ value: s.start, label: time(s.start), testid: 'slot-' + s.start })))
const currentText = computed(() =>
  props.currentStart
    ? props.currentEnd
      ? `${dayLabel(props.currentStart)}, ${timeRange(props.currentStart, props.currentEnd)}`
      : `${dayLabel(props.currentStart)}, ${time(props.currentStart)}`
    : '',
)
const chosenText = computed(() => (chosen.value ? `${dayLabel(chosen.value)}, ${time(chosen.value)} ${zoneAbbr(chosen.value)}` : ''))

let seq = 0
async function load() {
  if (!month.value) return
  const mine = ++seq
  loading.value = true
  loadError.value = null
  try {
    const r = await api.get<{ slots: { start: string }[] }>('host.get_reschedule_slots', { uid: props.uid, month: month.value })
    if (mine !== seq) return
    slots.value = Array.isArray(r?.slots) ? r.slots : []
    if (day.value && !days.value.includes(day.value)) day.value = null
  } catch (e) {
    if (mine !== seq) return
    loadError.value = e
    slots.value = []
  } finally {
    if (mine === seq) loading.value = false
  }
}
watch(
  () => props.open,
  (o) => {
    if (!o) return
    month.value = monthOf(props.currentStart || new Date().toISOString())
    day.value = null
    chosen.value = ''
    load()
  },
  { immediate: true },
)
watch(month, load)
watch(day, () => (chosen.value = ''))
</script>

<template>
  <UiDialog
    :open="open"
    :title="__('Reschedule booking')"
    :description="__('Times are in your zone: {0}.', [zone])"
    size="xl"
    data-testid="reschedule-dialog"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <p v-if="currentText" class="mb-4 text-sm text-ink-2">
      {{ __('Now booked:') }} <span class="tabular-nums text-ink">{{ currentText }}</span>
    </p>
    <div class="grid gap-6 md:grid-cols-[19rem_minmax(0,1fr)]">
      <UiCalendar
        v-model="day"
        v-model:month="month"
        size="md"
        :available-days="days"
        :time-zone="zone"
        :loading="loading"
        :aria-label="__('Pick a new date')"
      />
      <div class="min-w-0">
        <StateMessage v-if="loadError" state="error" :error="loadError" @retry="load" />
        <p v-else-if="!loading && !days.length" class="py-6 text-sm text-ink-2" data-testid="no-slots">{{ __('No free times this month.') }}</p>
        <p v-else-if="!day" class="py-6 text-sm text-ink-2">{{ __('Pick a day to see free times.') }}</p>
        <template v-else>
          <h3 class="mb-2 text-sm font-medium text-ink">
            {{ __('Free times') }}<span class="font-normal text-ink-2">{{ ', ' + dayLong(dayTimes[0]?.start || '') }}</span>
          </h3>
          <div class="max-h-64 overflow-y-auto p-0.5">
            <UiListbox
              :model-value="chosen || null"
              :options="options"
              :label="__('Free times, {0}', [dayLong(dayTimes[0]?.start || '')])"
              :columns="3"
              @update:model-value="(v) => (chosen = String(v))"
            />
          </div>
          <p v-if="dayTimes[0]" class="mt-2 text-xs text-ink-2">{{ zoneAbbr(dayTimes[0].start) }}</p>
        </template>
      </div>
    </div>
    <p role="status" aria-live="polite" class="mt-4 min-h-5 text-sm text-ink">
      <template v-if="chosenText">{{ __('New time:') }} <span class="font-medium tabular-nums">{{ chosenText }}</span></template>
    </p>
    <p v-if="error" role="alert" class="mt-2 text-sm font-medium text-danger" data-testid="reschedule-error">{{ error }}</p>
    <template #actions>
      <UiButton :label="__('Keep current time')" :disabled="busy" @click="emit('update:open', false)" />
      <UiButton variant="primary" :label="__('Reschedule')" :disabled="!chosen" :loading="busy" data-testid="reschedule-confirm" @click="emit('pick', chosen)" />
    </template>
  </UiDialog>
</template>
