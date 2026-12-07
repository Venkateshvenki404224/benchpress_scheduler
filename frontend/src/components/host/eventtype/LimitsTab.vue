<script setup lang="ts">
// Availability and limits tab: schedule, buffers, minimum notice, booking window, daily and weekly limit, open
// bookings per email, seats (group types only).
import { __, plural } from '@/i18n'
import { computed, ref } from 'vue'
import { UiInput, UiSelect, UiSwitch } from '@/components/ui'
import type { EventTypeForm, FieldErrors } from './model'

const props = defineProps<{ form: EventTypeForm; errors: FieldErrors; schedules: { value: string; label: string }[] }>()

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
const amount = computed(() => (Number.isFinite(props.form.min_notice_minutes) ? props.form.min_notice_minutes / mult.value : ''))
function setAmount(v: string) {
  props.form.min_notice_minutes = v === '' ? NaN : Math.round(Number(v) * mult.value)
}
function setUnit(v: string | number | null) {
  const a = Number(amount.value) || 0
  unit.value = String(v)
  props.form.min_notice_minutes = Math.round(a * mult.value)
}

const limit = (k: 'max_per_day' | 'max_per_week') => (props.form[k] ? props.form[k] : '')
function setLimit(k: 'max_per_day' | 'max_per_week', v: string) {
  props.form[k] = v === '' ? 0 : Number(v)
}
const intField = (k: 'window_days' | 'per_email_active_cap' | 'seats') => (Number.isFinite(props.form[k]) ? props.form[k] : '')
function setInt(k: 'window_days' | 'per_email_active_cap' | 'seats', v: string) {
  props.form[k] = v === '' ? NaN : Number(v)
}
const scheduleOptions = computed(() => {
  const o = [{ value: '', label: __('Working hours (default)') }, ...props.schedules]
  if (props.form.schedule && !o.some((x) => x.value === props.form.schedule)) o.push({ value: props.form.schedule, label: props.form.schedule })
  return o
})
const isTeam = computed(() => props.form.owner_kind === 'Team')
</script>

<template>
  <div class="grid gap-5" data-testid="tab-limits">
    <UiSelect
      v-if="!isTeam"
      v-model="form.schedule"
      :options="scheduleOptions"
      :label="__('Schedule')"
      :help="__('The weekly hours people can book you in.')"
      :error="errors.schedule"
      data-testid="f-schedule"
    />
    <p v-else class="rounded-md bg-subtle p-3 text-sm text-ink-muted">{{ __('Team types use each host\'s own weekly hours.') }}</p>

    <div class="grid gap-3 sm:grid-cols-2">
      <UiSelect v-model="form.buffer_before_min" :options="bufferOptions(form.buffer_before_min)" :label="__('Buffer before')" :error="errors.buffer_before_min" data-testid="f-buffer-before" />
      <UiSelect v-model="form.buffer_after_min" :options="bufferOptions(form.buffer_after_min)" :label="__('Buffer after')" :error="errors.buffer_after_min" data-testid="f-buffer-after" />
    </div>

    <div>
      <div class="grid gap-3 sm:grid-cols-2">
        <UiInput
          :model-value="amount"
          type="number"
          inputmode="numeric"
          min="0"
          :label="__('Minimum notice')"
          :error="errors.min_notice_minutes"
          data-testid="f-notice"
          @update:model-value="setAmount"
        />
        <UiSelect :model-value="unit" :options="UNITS" :label="__('Unit')" data-testid="f-notice-unit" @update:model-value="setUnit" />
      </div>
      <p v-if="!errors.min_notice_minutes" class="form-help">{{ __('People cannot book a time sooner than this.') }}</p>
    </div>

    <UiInput
      :model-value="intField('window_days')"
      type="number"
      inputmode="numeric"
      min="1"
      max="730"
      :label="__('Booking window (days ahead)')"
      :help="Number.isFinite(form.window_days) ? plural(form.window_days, 'Up to {0} day ahead', 'Up to {0} days ahead') : __('Up to {0} days ahead', ['…'])"
      :error="errors.window_days"
      data-testid="f-window"
      @update:model-value="(v: string) => setInt('window_days', v)"
    />

    <div class="grid gap-3 sm:grid-cols-2">
      <UiInput
        :model-value="limit('max_per_day')"
        type="number"
        inputmode="numeric"
        min="0"
        :label="__('Daily limit')"
        :help="__('Leave empty for no limit.')"
        :error="errors.max_per_day"
        data-testid="f-max-day"
        @update:model-value="(v: string) => setLimit('max_per_day', v)"
      />
      <UiInput
        :model-value="limit('max_per_week')"
        type="number"
        inputmode="numeric"
        min="0"
        :label="__('Weekly limit')"
        :help="__('Leave empty for no limit.')"
        :error="errors.max_per_week"
        data-testid="f-max-week"
        @update:model-value="(v: string) => setLimit('max_per_week', v)"
      />
    </div>

    <UiInput
      :model-value="intField('per_email_active_cap')"
      type="number"
      inputmode="numeric"
      min="1"
      max="100"
      :label="__('Open bookings per email')"
      :help="__('How many upcoming bookings one email address can hold for this type.')"
      :error="errors.per_email_active_cap"
      data-testid="f-email-cap"
      @update:model-value="(v: string) => setInt('per_email_active_cap', v)"
    />

    <section class="grid gap-3 border-t border-line pt-5" :aria-label="__('Seats')">
      <template v-if="form.kind === 'Group'">
        <UiInput
          :model-value="intField('seats')"
          type="number"
          inputmode="numeric"
          min="1"
          max="500"
          :label="__('Seats')"
          :help="__('How many people can book the same time (1 to 500).')"
          :error="errors.seats"
          data-testid="f-seats"
          @update:model-value="(v: string) => setInt('seats', v)"
        />
        <UiSwitch v-model="form.show_seats_left" :label="__('Show seats left')" :help="__('The booking page shows how many seats are still free.')" data-testid="f-seats-left" />
      </template>
      <p v-else class="text-sm text-ink-muted" data-testid="seats-note">{{ __('Seats apply to group types. Set the kind to Group on the Details tab to use them.') }}</p>
    </section>
  </div>
</template>
