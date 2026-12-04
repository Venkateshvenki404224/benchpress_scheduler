<script setup lang="ts">
// Reschedule: a month calendar and the free times of the chosen day, from host.get_reschedule_slots (the booking's own
// slot counts as free). Everything is shown in the host's zone. Emits `pick` with the UTC start; the caller saves.
import { computed, ref, watch } from 'vue'
import { UiButton, UiCalendar, UiDialog } from '@/components/ui'
import StateMessage from '@/components/common/StateMessage.vue'
import { api } from '@/api'
import { __ } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { fmt, hostZone, localDay, dayLong, zoneAbbr } from '@/lib/when'

const props = defineProps<{ open: boolean; uid: string; currentStart?: string; busy?: boolean; error?: string }>()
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

async function load() {
  if (!month.value) return
  loading.value = true
  loadError.value = null
  try {
    const r = await api.get<{ slots: { start: string }[] }>('host.get_reschedule_slots', { uid: props.uid, month: month.value })
    slots.value = Array.isArray(r?.slots) ? r.slots : []
    if (day.value && !days.value.includes(day.value)) day.value = null
  } catch (e) {
    loadError.value = e
    slots.value = []
  } finally {
    loading.value = false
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
  <UiDialog :open="open" :title="__('Reschedule booking')" size="xl" icon="lucide-calendar-clock" data-testid="reschedule-dialog" @update:open="(v) => emit('update:open', v)">
    <p class="mb-3 text-sm text-ink-muted">
      {{ __('Times are in your zone: {0}.').replace('{0}', zone) }}
    </p>
    <div class="grid gap-4 md:grid-cols-[19rem_minmax(0,1fr)]">
      <UiCalendar v-model="day" size="md" v-model:month="month" :available-days="days" :time-zone="zone" :loading="loading" :aria-label="__('Pick a new date')" />
      <div class="min-w-0">
        <StateMessage v-if="loadError" state="error" :error="loadError" @retry="load" />
        <p v-else-if="!loading && !days.length" class="py-6 text-sm text-ink-muted" data-testid="no-slots">{{ __('No free times this month.') }}</p>
        <p v-else-if="!day" class="py-6 text-sm text-ink-muted">{{ __('Pick a day to see free times.') }}</p>
        <template v-else>
          <h3 class="mb-2 text-sm font-semibold text-ink">{{ dayLong(dayTimes[0]?.start || '') }}</h3>
          <ul class="grid max-h-64 grid-cols-2 gap-2 overflow-y-auto sm:grid-cols-3" role="listbox" :aria-label="__('Free times')">
            <li v-for="s in dayTimes" :key="s.start" role="presentation">
              <button
                type="button"
                role="option"
                :aria-selected="chosen === s.start"
                class="btn btn-sm w-full min-h-11 tabular-nums"
                :class="chosen === s.start ? 'btn-primary' : 'btn-outline-primary'"
                :data-testid="'slot-' + s.start"
                @click="chosen = s.start"
              >
                {{ fmt(s.start, { hour: 'numeric', minute: '2-digit' }) }}
              </button>
            </li>
          </ul>
          <p v-if="dayTimes[0]" class="mt-2 text-xs text-ink-faint">{{ zoneAbbr(dayTimes[0].start) }}</p>
        </template>
      </div>
    </div>
    <p v-if="error" role="alert" class="mt-3 text-sm font-semibold text-bc-danger-ink" data-testid="reschedule-error">{{ error }}</p>
    <template #actions>
      <UiButton variant="outline" @click="emit('update:open', false)">{{ __('Keep current time') }}</UiButton>
      <UiButton variant="primary" :disabled="!chosen || busy" data-testid="reschedule-confirm" @click="emit('pick', chosen)">{{ busy ? __('Saving') : __('Reschedule') }}</UiButton>
    </template>
  </UiDialog>
</template>
