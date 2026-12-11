<script setup lang="ts">
// Add or edit a webhook (ux spec 44 section 6.9): UiDialog with a UiForm. Address, events, on/off. The form checks on
// Save: the address error shows by its field (UiForm `errors`, cleared when the field is edited), "Pick at least one
// event." under the events. Typed values stay on error. The signing secret is never part of this form (it is shown
// once after creating, or after Rotate, in SecretDialog).
import { ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiButton, UiCheckbox, UiDialog, UiForm, UiInput, UiSwitch } from '@/components/ui'
import { api, ApiError } from '@/api'
import { errorMessage } from '@/lib/errors'
import { WEBHOOK_EVENTS } from './state'

export interface Webhook {
  name: string
  url: string
  scope: string
  events: string[]
  is_active: number | boolean
  paused_reason: string
  failure_count: number
}

const props = defineProps<{ open: boolean; hook: Webhook | null }>()
const emit = defineEmits<{ 'update:open': [boolean]; saved: [{ webhook: Webhook; secret?: string }] }>()

const url = ref('')
const events = ref<string[]>([])
const active = ref(true)
const saving = ref(false)
const error = ref('')
const eventsError = ref('')
const fieldErrors = ref<Record<string, string>>({})
const saveError = ref<unknown>(null)

watch(
  () => props.open,
  (o) => {
    if (!o) return
    url.value = props.hook?.url || ''
    events.value = props.hook ? [...props.hook.events] : WEBHOOK_EVENTS.map((e) => e.value)
    active.value = props.hook ? !!props.hook.is_active : true
    error.value = ''
    eventsError.value = ''
    fieldErrors.value = {}
    saveError.value = null
  },
  { immediate: true },
)

function toggle(ev: string, on: boolean | 'indeterminate') {
  const set = new Set(events.value)
  if (on === true) set.add(ev)
  else set.delete(ev)
  events.value = WEBHOOK_EVENTS.map((e) => e.value).filter((v) => set.has(v))
  if (events.value.length) eventsError.value = ''
}

async function save() {
  error.value = ''
  eventsError.value = ''
  saveError.value = null
  const u = url.value.trim()
  let parsed: URL | null = null
  try {
    parsed = new URL(u)
  } catch {
    parsed = null
  }
  const errs: Record<string, string> = {}
  if (!parsed || !/^https?:$/.test(parsed.protocol)) errs.url = __('Enter a full address that starts with https:// (or http:// for a local test).')
  fieldErrors.value = errs
  if (!events.value.length) eventsError.value = __('Pick at least one event.')
  if (errs.url || eventsError.value) return
  saving.value = true
  try {
    const webhook: Record<string, any> = { url: u, events: events.value, is_active: active.value ? 1 : 0, scope: props.hook?.scope || 'Workspace' }
    if (props.hook) webhook.name = props.hook.name
    const r = await api.post<{ webhook: Webhook; secret?: string }>('integrations.save_webhook', { webhook })
    emit('saved', r)
    emit('update:open', false)
  } catch (e) {
    const named = e instanceof ApiError && e.data?.fields && Object.keys(e.data.fields).length > 0
    if (named) saveError.value = e
    else error.value = __('Not saved. {0}', [errorMessage(e)])
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UiDialog :open="open" :title="hook ? __('Edit webhook') : __('Add webhook')" size="md" data-testid="webhook-dialog" @update:open="(v: boolean) => emit('update:open', v)">
    <UiForm :summary="false" :errors="fieldErrors" :server-error="saveError" class="grid gap-5" data-testid="webhook-form" @submit="save">
      <UiInput
        v-model="url"
        name="url"
        :label="__('Address that receives events')"
        inputmode="url"
        autocomplete="off"
        spellcheck="false"
        autocapitalize="none"
        placeholder="https://example.com/hooks/benchpress"
        data-testid="webhook-url"
      />
      <fieldset class="m-0 grid gap-1 border-0 p-0" :aria-describedby="eventsError ? 'webhook-events-error' : undefined">
        <legend class="mb-1 text-sm font-medium text-ink">{{ __('Events') }}</legend>
        <UiCheckbox
          v-for="e in WEBHOOK_EVENTS"
          :key="e.value"
          :model-value="events.includes(e.value)"
          :label="__(e.label)"
          :data-testid="'webhook-event-' + e.value"
          @update:model-value="(v: boolean | 'indeterminate') => toggle(e.value, v)"
        />
        <p v-if="eventsError" id="webhook-events-error" class="text-sm font-medium text-danger" data-testid="webhook-events-error">
          <span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ eventsError }}
        </p>
      </fieldset>
      <UiSwitch v-model="active" :label="__('Send events to this address')" data-testid="webhook-active" />
      <p v-if="error" role="alert" class="text-sm font-medium text-danger" data-testid="webhook-error">{{ error }}</p>
      <div class="flex flex-wrap justify-end gap-2">
        <UiButton :label="__('Cancel')" data-testid="webhook-cancel" @click="emit('update:open', false)" />
        <UiButton type="submit" variant="primary" :label="__('Save')" :loading="saving" data-testid="webhook-save" />
      </div>
    </UiForm>
  </UiDialog>
</template>
