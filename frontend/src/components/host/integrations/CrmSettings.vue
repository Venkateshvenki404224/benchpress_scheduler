<script setup lang="ts">
// Admin "Zoho CRM" settings (owner must-have, 4 Dec). Shown under the Zoho card even before Zoho is linked: the
// choices are saved now and apply once Zoho is linked. Saved through integrations.save_crm_settings.
import { computed, reactive, ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiInput, UiRadioGroup, UiSelect, UiSwitch } from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { CRM_DEFAULTS, type CrmSettings } from './state'

const props = defineProps<{ settings?: CrmSettings | null; linked: boolean }>()
const emit = defineEmits<{ saved: [CrmSettings] }>()

const form = reactive<CrmSettings>({ ...CRM_DEFAULTS, ...(props.settings || {}) })
watch(
  () => props.settings,
  (s) => s && Object.assign(form, s),
)
const saving = ref(false)
const errors = ref<Record<string, string>>({})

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
    toast.success(__('Zoho CRM settings saved'))
    emit('saved', { ...form })
  } catch (e: any) {
    const msg = errorMessage(e)
    const fields: string[] = Array.isArray(e?.data?.fields) ? e.data.fields : []
    errors.value = fields.length ? Object.fromEntries(fields.map((f) => [f, msg])) : { _form: msg }
    toast.error(msg)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form class="grid gap-4 border-t border-line pt-4" data-testid="crm-settings" @submit.prevent="save">
    <div>
      <h3 class="text-sm font-bold text-ink">{{ __('Zoho CRM') }}</h3>
      <p v-if="!linked" class="mt-1 text-xs text-ink-muted" data-testid="crm-settings-note">{{ __('These choices are saved now and apply once you link Zoho.') }}</p>
    </div>
    <UiRadioGroup v-model="form.crm_record_type" :label="__('Save new bookings as')" :options="modes" :error="errors.crm_record_type" data-testid="crm-mode" />
    <UiInput v-model="form.crm_lead_source" :label="__('Lead source')" :error="errors.crm_lead_source" maxlength="80" data-testid="crm-lead-source" />
    <UiSwitch :model-value="!!form.crm_trigger_workflows" @update:model-value="(v: boolean) => (form.crm_trigger_workflows = v ? 1 : 0)" :label="__('Run Zoho workflow rules')" :help="__('Let your Zoho automations react to records created from bookings.')" data-testid="crm-workflows" />
    <UiSelect v-model="form.crm_cancel_action" :label="__('When a booking is cancelled')" :options="cancelOptions" :error="errors.crm_cancel_action" data-testid="crm-cancel" />
    <p v-if="errors._form" role="alert" class="form-error" data-testid="crm-error">{{ errors._form }}</p>
    <div>
      <button type="submit" class="btn btn-primary max-lg:min-h-11" :disabled="saving" data-testid="crm-save">
        <span v-if="saving" class="lucide-loader-circle size-4 animate-spin" aria-hidden="true"></span>{{ __('Save') }}
      </button>
    </div>
  </form>
</template>
