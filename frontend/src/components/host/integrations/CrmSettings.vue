<script setup lang="ts">
// Admin "Zoho CRM" settings (ux spec 44 section 6.9; owner must-have, 4 Dec). Opened from the Zoho card's "CRM settings"
// button in CrmDialog (owner, 11 Dec 2026), even before Zoho is linked: the choices are saved now and apply once Zoho is linked. A UiForm saved through
// integrations.save_crm_settings; "Saved" shows beside Save (crm-saved) and stays until the next edit, then "Unsaved
// changes". No toast (ux spec 44 section 10, row 8). A refusal shows by the field the server names, else beside Save.
// Footer like every other dialog (48 M16): the status line at the inline start, then Cancel and Save at the end.
// Cancel (emits `cancel`) closes the dialog; what was saved stays saved.
import { computed, reactive, ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiButton, UiForm, UiInput, UiRadioGroup, UiSelect, UiSwitch } from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { CRM_DEFAULTS, type CrmSettings } from './state'

const props = defineProps<{ settings?: CrmSettings | null; linked: boolean }>()
const emit = defineEmits<{ saved: [CrmSettings]; cancel: [] }>()

const form = reactive<CrmSettings>({ ...CRM_DEFAULTS, ...(props.settings || {}) })
const last = ref<CrmSettings>({ ...form })
watch(
  () => props.settings,
  (s) => {
    if (!s) return
    Object.assign(form, s)
    last.value = { ...form }
  },
)
const saving = ref(false)
const errors = ref<Record<string, string>>({})
const status = ref<'idle' | 'saved'>('idle')
// UiForm shows the server's message by the Lead source field until it is edited (a new object only when it changes).
const formErrors = computed(() => ({ crm_lead_source: errors.value.crm_lead_source }))
const dirty = computed(() => (Object.keys(CRM_DEFAULTS) as (keyof CrmSettings)[]).some((k) => String(form[k]) !== String(last.value[k])))
watch(
  () => ({ ...form }),
  () => {
    if (status.value === 'saved' && dirty.value) status.value = 'idle'
  },
)

const modes = computed(() => [
  { value: 'Lead', label: __('Lead'), help: __('The invitee becomes a Lead, matched by email.') },
  { value: 'Contact', label: __('Contact'), help: __('The invitee becomes a Contact, matched by email.') },
  { value: 'Contact and Account', label: __('Contact and Account'), help: __("We find or create the company from the booking's Company answer or the email domain.") },
])
const cancelOptions = computed(() => [
  { value: 'Mark cancelled', label: __('Mark the event as cancelled') },
  { value: 'Do nothing', label: __('Leave the event as it is') },
])

async function save() {
  errors.value = {}
  saving.value = true
  try {
    const saved = await api.post<CrmSettings>('integrations.save_crm_settings', {
      settings: {
        crm_record_type: form.crm_record_type,
        crm_lead_source: form.crm_lead_source,
        crm_trigger_workflows: form.crm_trigger_workflows ? 1 : 0,
        crm_cancel_action: form.crm_cancel_action,
      },
    })
    if (saved) Object.assign(form, saved)
    last.value = { ...form }
    status.value = 'saved'
    emit('saved', { ...form })
  } catch (e: any) {
    const msg = errorMessage(e)
    const fields: string[] = Array.isArray(e?.data?.fields) ? e.data.fields : e?.data?.fields && typeof e.data.fields === 'object' ? Object.keys(e.data.fields) : []
    errors.value = fields.length ? Object.fromEntries(fields.map((f) => [f, msg])) : { _form: msg }
    status.value = 'idle'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UiForm :summary="false" :errors="formErrors" class="grid gap-5" data-testid="crm-settings" @submit="save">
    <p v-if="!linked" class="text-sm text-ink-2" data-testid="crm-settings-note">{{ __('These choices are saved now and apply once you link Zoho.') }}</p>
    <UiRadioGroup v-model="form.crm_record_type" :label="__('Save new bookings as')" :options="modes" :error="errors.crm_record_type" data-testid="crm-mode" />
    <UiInput v-model="form.crm_lead_source" name="crm_lead_source" :label="__('Lead source')" maxlength="80" data-testid="crm-lead-source" />
    <UiSwitch
      :model-value="!!form.crm_trigger_workflows"
      :label="__('Run Zoho workflow rules')"
      :help="__('Let your Zoho automations react to records created from bookings.')"
      data-testid="crm-workflows"
      @update:model-value="(v: boolean) => (form.crm_trigger_workflows = v ? 1 : 0)"
    />
    <UiSelect v-model="form.crm_cancel_action" :label="__('When a booking is cancelled')" :options="cancelOptions" :error="errors.crm_cancel_action" data-testid="crm-cancel" />
    <div class="flex flex-wrap items-center justify-end gap-x-2 gap-y-2">
      <p role="status" aria-live="polite" class="me-auto min-w-0 text-sm">
        <span v-if="errors._form" class="inline-flex items-start gap-1.5 font-medium text-danger" data-testid="crm-error"
          ><span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ __('Not saved. {0}', [errors._form]) }}</span
        >
        <span v-else-if="status === 'saved'" class="inline-flex items-center gap-1.5 text-ink-2" data-testid="crm-saved"
          ><span class="lucide-check size-4 shrink-0 text-ok" aria-hidden="true"></span>{{ __('Saved') }}</span
        >
        <span v-else-if="dirty" class="text-ink-2">{{ __('Unsaved changes') }}</span>
      </p>
      <UiButton :label="__('Cancel')" data-testid="crm-dialog-cancel" @click="emit('cancel')" />
      <UiButton type="submit" variant="primary" :label="__('Save')" :loading="saving" data-testid="crm-save" />
    </div>
  </UiForm>
</template>
