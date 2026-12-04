<script setup lang="ts">
// R-CAL-02: after connecting Google or Zoho Calendar the host ticks the calendars that block time on the booking page
// and picks the one that receives new bookings. Saves through integrations.set_calendar_selection, which returns the
// refreshed card (emitted as `saved`). Shown only for a connected card that lists calendars.
import { computed, ref, watch } from 'vue'
import { UiButton, UiCheckbox, UiRadioGroup } from '@/components/ui'
import { __ } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import type { CardCalendar } from './state'

const props = defineProps<{ provider: string; calendars: CardCalendar[] }>()
const emit = defineEmits<{ saved: [card: any] }>()

const blocks = ref<Record<string, boolean>>({})
const dest = ref<string>('')
const saving = ref(false)
const error = ref('')

function reset() {
  blocks.value = Object.fromEntries(props.calendars.map((c) => [c.id, !!c.check_conflicts]))
  dest.value = props.calendars.find((c) => c.is_destination)?.id || ''
  error.value = ''
}
watch(() => props.calendars, reset, { immediate: true, deep: true })

const dirty = computed(
  () =>
    props.calendars.some((c) => !!c.check_conflicts !== !!blocks.value[c.id]) ||
    dest.value !== (props.calendars.find((c) => c.is_destination)?.id || ''),
)
const destOptions = computed(() => props.calendars.map((c) => ({ value: c.id, label: c.name })))

async function save() {
  saving.value = true
  error.value = ''
  try {
    const card = await api.post('integrations.set_calendar_selection', {
      provider: props.provider,
      calendars: props.calendars.map((c) => ({ id: c.id, check_conflicts: blocks.value[c.id] ? 1 : 0, is_destination: dest.value === c.id ? 1 : 0 })),
    })
    emit('saved', card)
    toast.success(__('Calendar choice saved'))
  } catch (e) {
    error.value = errorMessage(e)
    toast.error(__('Not saved. {0}', [error.value]))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="grid gap-4 rounded-md border border-line p-3" :data-testid="'cal-select-' + provider">
    <fieldset class="m-0 border-0 p-0">
      <legend class="form-label">{{ __('Calendars to check for busy time') }}</legend>
      <p class="mb-1 text-xs text-ink-muted">{{ __('Events on ticked calendars block your booking page. Untick a shared or family calendar to ignore it.') }}</p>
      <UiCheckbox v-for="c in calendars" :key="c.id" v-model="blocks[c.id]" :label="c.name" data-testid="cal-check" />
    </fieldset>
    <UiRadioGroup
      v-model="dest"
      :options="destOptions"
      :label="__('Add new bookings to')"
      :name="'dest-' + provider"
      data-testid="cal-destination"
    />
    <p v-if="error" class="text-sm text-bc-danger-ink" role="alert">{{ error }}</p>
    <div><UiButton variant="primary" :label="__('Save calendars')" :loading="saving" :disabled="!dirty" data-testid="cal-save" @click="save" /></div>
  </div>
</template>
