<script setup lang="ts">
// Availability and limits tab (44-ux-spec.md section 6.2): schedule, minimum notice (a number and a unit), booking
// window, buffers, daily and weekly limit, open bookings per email, seats (group types only). Every number is a
// UiNumberField: it commits on Enter or when left, and a value outside its range stays as typed with its message.
// An empty number is kept as "not a number" in the form, so the editor's check names it (model.ts validate).
import { __, plural } from '@/i18n'
import { computed, ref } from 'vue'
import { UiNumberField, UiSelect, UiSwitch } from '@/components/ui'
import type { EventTypeForm, FieldErrors } from './model'

const props = defineProps<{ form: EventTypeForm; errors: FieldErrors; schedules: { value: string; label: string }[] }>()

const shown = (v: number) => (Number.isFinite(v) ? v : null)
const kept = (v: number | null) => (v == null ? NaN : v)

const BUFFERS = [0, 5, 10, 15, 20, 30, 45, 60, 90, 120]
const bufferOptions = (current: number) =>
  [...new Set([...BUFFERS, current])].sort((a, b) => a - b).map((m) => ({ value: m, label: m === 0 ? __('None') : __('{0} min', [m]) }))

// Minimum notice is stored in minutes; the form shows a number and a unit.
const UNITS = [
  { value: 'minutes', label: __('Minutes'), mult: 1 },
  { value: 'hours', label: __('Hours'), mult: 60 },
  { value: 'days', label: __('Days'), mult: 1440 },
]
const initial = props.form.min_notice_minutes
const unit = ref(initial > 0 && initial % 1440 === 0 ? 'days' : initial > 0 && initial % 60 === 0 ? 'hours' : 'minutes')
const mult = computed(() => UNITS.find((u) => u.value === unit.value)!.mult)
const amount = computed(() => (Number.isFinite(props.form.min_notice_minutes) ? props.form.min_notice_minutes / mult.value : null))
function setAmount(v: number | null) {
  props.form.min_notice_minutes = v == null ? NaN : Math.round(v * mult.value)
}
function setUnit(v: string | number | null) {
  const a = Number(amount.value) || 0
  unit.value = String(v)
  props.form.min_notice_minutes = Math.round(a * mult.value)
}

// Daily and weekly limits: empty means no limit (0 in the record).
const limit = (k: 'max_per_day' | 'max_per_week') => (props.form[k] ? props.form[k] : null)
function setLimit(k: 'max_per_day' | 'max_per_week', v: number | null) {
  props.form[k] = v == null ? 0 : v
}
const scheduleOptions = computed(() => {
  const o = [{ value: '', label: __('Working hours (default)') }, ...props.schedules]
  if (props.form.schedule && !o.some((x) => x.value === props.form.schedule)) o.push({ value: props.form.schedule, label: props.form.schedule })
  return o
})
const isTeam = computed(() => props.form.owner_kind === 'Team')
</script>

<template>
  <div class="flex flex-col gap-6" data-testid="tab-limits">
    <UiSelect
      v-if="!isTeam"
      v-model="form.schedule"
      :options="scheduleOptions"
      :label="__('Schedule')"
      :help="__('The weekly hours people can book you in.')"
      :error="errors.schedule"
      data-testid="f-schedule"
    />
    <p v-else class="text-sm text-ink-2">{{ __("Team types use each host's own weekly hours.") }}</p>

    <div class="flex flex-col gap-1">
      <div class="grid gap-4 sm:grid-cols-2">
        <UiNumberField
          :model-value="amount"
          :min="0"
          :buttons="false"
          :label="__('Minimum notice')"
          name="min_notice_minutes"
          :error="errors.min_notice_minutes"
          :help="errors.min_notice_minutes ? undefined : __('People cannot book a time sooner than this.')"
          data-testid="f-notice"
          @update:model-value="setAmount"
        />
        <UiSelect :model-value="unit" :options="UNITS" :label="__('Unit')" data-testid="f-notice-unit" @update:model-value="setUnit" />
      </div>
    </div>

    <UiNumberField
      :model-value="shown(form.window_days)"
      :min="1"
      :max="730"
      :buttons="false"
      :label="__('Booking window (days ahead)')"
      name="window_days"
      :help="!errors.window_days && Number.isFinite(form.window_days) ? plural(form.window_days, __('Up to {0} day ahead'), __('Up to {0} days ahead')) : undefined"
      :error="errors.window_days"
      data-testid="f-window"
      @update:model-value="(v: number | null) => (form.window_days = kept(v))"
    />

    <div class="grid gap-4 sm:grid-cols-2">
      <UiSelect v-model="form.buffer_before_min" :options="bufferOptions(form.buffer_before_min)" :label="__('Buffer before')" :error="errors.buffer_before_min" data-testid="f-buffer-before" />
      <UiSelect v-model="form.buffer_after_min" :options="bufferOptions(form.buffer_after_min)" :label="__('Buffer after')" :error="errors.buffer_after_min" data-testid="f-buffer-after" />
    </div>

    <div class="grid gap-4 sm:grid-cols-2">
      <UiNumberField
        :model-value="limit('max_per_day')"
        :min="0"
        :max="1000"
        :buttons="false"
        :label="__('Daily limit')"
        name="max_per_day"
        :help="__('Leave empty for no limit.')"
        :error="errors.max_per_day"
        data-testid="f-max-day"
        @update:model-value="(v: number | null) => setLimit('max_per_day', v)"
      />
      <UiNumberField
        :model-value="limit('max_per_week')"
        :min="0"
        :max="5000"
        :buttons="false"
        :label="__('Weekly limit')"
        name="max_per_week"
        :help="__('Leave empty for no limit.')"
        :error="errors.max_per_week"
        data-testid="f-max-week"
        @update:model-value="(v: number | null) => setLimit('max_per_week', v)"
      />
    </div>

    <UiNumberField
      :model-value="shown(form.per_email_active_cap)"
      :min="1"
      :max="100"
      :buttons="false"
      :label="__('Open bookings per email')"
      name="per_email_active_cap"
      :help="__('How many upcoming bookings one email address can hold for this type.')"
      :error="errors.per_email_active_cap"
      data-testid="f-email-cap"
      @update:model-value="(v: number | null) => (form.per_email_active_cap = kept(v))"
    />

    <section class="flex flex-col gap-3 border-t border-line pt-6" :aria-label="__('Seats')">
      <template v-if="form.kind === 'Group'">
        <UiNumberField
          :model-value="shown(form.seats)"
          :min="1"
          :max="500"
          :buttons="false"
          :label="__('Seats')"
          name="seats"
          :help="__('How many people can book the same time (1 to 500).')"
          :error="errors.seats"
          data-testid="f-seats"
          @update:model-value="(v: number | null) => (form.seats = kept(v))"
        />
        <UiSwitch v-model="form.show_seats_left" :label="__('Show seats left')" :help="__('The booking page shows how many seats are still free.')" data-testid="f-seats-left" />
      </template>
      <p v-else class="text-sm text-ink-2" data-testid="seats-note">{{ __('Seats apply to group types. Set the kind to Group on the Details tab to use them.') }}</p>
    </section>
  </div>
</template>
