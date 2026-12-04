<script setup lang="ts">
// Availability (plan 4.1, T-29): the host's schedules. Weekly hours with several ranges per day, a searchable time
// zone (preset from the browser on first run), a default switch, delete. Overlaps are refused by the server, whose
// message names the day; it is shown above the list and the day row is marked. Date overrides are edited by DateOverrides (T-45).
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import DateOverrides from '@/components/host/DateOverrides.vue'
import WeeklyHours, { type HourRange } from '@/components/host/WeeklyHours.vue'
import { UiButton, UiCombobox, UiDialog, UiInput, UiPanel, UiSelect, UiSwitch } from '@/components/ui'
import { __ } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { browserZone, zoneOptions } from '@/lib/zones'
import { session } from '@/stores/session'

interface Schedule {
  name?: string
  title: string
  timezone: string
  is_default: number | boolean
  hours: HourRange[]
  overrides: any[]
}
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

const loading = ref(true)
const loadError = ref<unknown>(null)
const schedules = ref<Schedule[]>([])
const current = ref<string>('')
const form = ref<Schedule>(blank())
const saving = ref(false)
const saveError = ref('')
const errorDay = ref('')
const presetNote = ref(false)
const confirmDelete = ref(false)
const deleting = ref(false)

function blank(): Schedule {
  return {
    title: __('Working hours'),
    timezone: browserZone(),
    is_default: 1,
    hours: DAYS.slice(0, 5).map((day) => ({ day, start: '09:00', end: '17:00' })),
    overrides: [],
  }
}
function select(name: string) {
  const s = schedules.value.find((x) => x.name === name)
  current.value = name
  form.value = s ? JSON.parse(JSON.stringify(s)) : blank()
  saveError.value = ''
  errorDay.value = ''
}
async function load(keep?: string) {
  loading.value = true
  loadError.value = null
  try {
    const rows = await api.get<Schedule[]>('host.list_schedules')
    schedules.value = Array.isArray(rows) ? rows : []
    if (!schedules.value.length) {
      current.value = ''
      form.value = blank()
      presetNote.value = true
    } else {
      presetNote.value = false
      select(keep && schedules.value.some((s) => s.name === keep) ? keep : (schedules.value.find((s) => s.is_default) || schedules.value[0]).name!)
    }
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(() => load())

function newSchedule() {
  current.value = ''
  form.value = { ...blank(), title: __('New schedule'), is_default: 0, timezone: form.value.timezone || browserZone() }
  presetNote.value = false
  saveError.value = ''
  errorDay.value = ''
}

const scheduleOptions = computed(() => [
  ...schedules.value.map((s) => ({ value: s.name!, label: s.title + (s.is_default ? ' (' + __('default') + ')' : '') })),
  ...(current.value === '' && schedules.value.length ? [{ value: '', label: form.value.title || __('New schedule') }] : []),
])
const hour12 = computed(() => (session.host?.time_format || session.settings?.time_format || '12h').startsWith('12'))
const weekStart = computed(() => session.settings?.week_start || 'Monday')
// An error that is not about a weekday belongs to the overrides (the server names dates there).
const overrideError = computed(() => (saveError.value && !errorDay.value && /overlap|override|\d{4}-\d{2}-\d{2}/i.test(saveError.value) ? saveError.value : ''))
const hasHours = computed(() => form.value.hours.length > 0)

async function save() {
  saveError.value = ''
  errorDay.value = ''
  if (!form.value.title.trim()) {
    saveError.value = __('Give the schedule a name.')
    return
  }
  saving.value = true
  try {
    const payload: Record<string, any> = {
      title: form.value.title.trim(),
      timezone: form.value.timezone,
      is_default: form.value.is_default ? 1 : 0,
      hours: form.value.hours,
      overrides: form.value.overrides || [],
    }
    if (current.value) payload.name = current.value
    const saved = await api.post<Schedule>('host.save_schedule', { schedule: payload })
    toast.success(__('Availability saved'))
    await load(saved?.name || current.value)
  } catch (e: any) {
    const msg = errorMessage(e)
    saveError.value = msg
    errorDay.value = DAYS.find((d) => msg.includes(d) || msg.includes(__(d))) || ''
    toast.error(__('Not saved. {0}', [msg]))
  } finally {
    saving.value = false
  }
}
async function remove() {
  deleting.value = true
  try {
    await api.post('host.delete_schedule', { name: current.value })
    toast.success(__('Schedule deleted'))
    confirmDelete.value = false
    await load()
  } catch (e) {
    toast.error(errorMessage(e))
    confirmDelete.value = false
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div data-testid="page-availability">
    <PageHeader :title="__('Availability')" :subtitle="__('When people can book you')">
      <template #actions>
        <UiButton v-if="!loading && !loadError" variant="outline" icon="lucide-plus" :label="__('New schedule')" data-testid="new-schedule" @click="newSchedule" />
      </template>
    </PageHeader>

    <StateMessage v-if="loading" state="loading" :rows="6" />
    <StateMessage v-else-if="loadError" state="error" :error="loadError" @retry="load()" />
    <div v-else class="grid max-w-3xl gap-4">
      <UiSelect v-if="schedules.length > 1 || (schedules.length && !current)" :model-value="current" :options="scheduleOptions" :label="__('Schedule')" data-testid="schedule-picker" @update:model-value="select(String($event ?? ''))" />

      <p v-if="presetNote" class="rounded-md bg-subtle p-3 text-sm text-ink-muted" data-testid="first-run-note">
        {{ __('No schedule yet. We started you with weekday hours, 9 to 5, in your browser\'s time zone. Change anything, then save.') }}
      </p>

      <UiPanel :title="__('Weekly hours')" data-testid="weekly-panel">
        <div class="grid gap-4">
          <div class="grid gap-3 sm:grid-cols-2">
            <UiInput v-model="form.title" :label="__('Schedule name')" data-testid="f-title" />
            <UiCombobox v-model="form.timezone" :options="zoneOptions(form.timezone)" :label="__('Time zone')" :clearable="false" data-testid="f-timezone" @update:model-value="(v) => v && (form.timezone = String(v))" />
          </div>
          <UiSwitch :model-value="!!form.is_default" @update:model-value="form.is_default = $event ? 1 : 0" :label="__('Use as my default schedule')" :disabled="schedules.length === 0" data-testid="f-default" />

          <div v-if="saveError" role="alert" class="flex items-start gap-3 rounded-md border border-bc-danger-line bg-bc-danger-bg p-3 text-sm text-bc-danger-ink" data-testid="save-error">
            <span class="lucide-circle-x mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
            <span class="font-semibold">{{ saveError }}</span>
          </div>

          <WeeklyHours v-model="form.hours" :hour12="hour12" :week-start="weekStart" :error-day="errorDay" />
          <p v-if="!hasHours" class="text-sm text-ink-muted" data-testid="no-hours">{{ __('Every day is off, so nobody can book you with this schedule.') }}</p>
        </div>
        <template #footer>
          <div class="flex flex-wrap items-center justify-between gap-2">
            <UiButton v-if="current && !form.is_default" variant="outline-danger" icon="lucide-trash-2" :label="__('Delete schedule')" data-testid="delete-schedule" @click="confirmDelete = true" />
            <span v-else></span>
            <UiButton variant="primary" :label="__('Save')" :loading="saving" data-testid="save-schedule" @click="save" />
          </div>
        </template>
      </UiPanel>

      <UiPanel :title="__('Date overrides')" data-testid="overrides-panel">
        <p class="mb-3 text-sm text-ink-muted">{{ __('Close a date or give it different hours. An override replaces your weekly hours on those days. Saved with the schedule above.') }}</p>
        <DateOverrides v-model="form.overrides" :hour12="hour12" :time-zone="form.timezone" :error-text="overrideError" />
      </UiPanel>
    </div>

    <UiDialog v-model:open="confirmDelete" :title="__('Delete this schedule?')">
      <p class="text-sm text-ink-muted">{{ __('Event types that use it fall back to your default schedule.') }}</p>
      <template #actions>
        <UiButton variant="outline" :label="__('Keep it')" @click="confirmDelete = false" />
        <UiButton variant="danger" :label="__('Delete')" :loading="deleting" data-testid="confirm-delete-schedule" @click="remove" />
      </template>
    </UiDialog>
  </div>
</template>
