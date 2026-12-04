<script setup lang="ts">
// Add or edit a webhook: address, events, on/off. The signing secret is never part of this form (it is shown once
// after creating, or after Rotate, in SecretDialog).
import { ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiCheckbox, UiDialog, UiSwitch } from '@/components/ui'
import { api } from '@/api'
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
const urlError = ref('')

watch(
  () => props.open,
  (o) => {
    if (!o) return
    url.value = props.hook?.url || ''
    events.value = props.hook ? [...props.hook.events] : WEBHOOK_EVENTS.map((e) => e.value)
    active.value = props.hook ? !!props.hook.is_active : true
    error.value = ''
    urlError.value = ''
  },
  { immediate: true },
)

function toggle(ev: string, on: boolean | 'indeterminate') {
  const set = new Set(events.value)
  if (on === true) set.add(ev)
  else set.delete(ev)
  events.value = WEBHOOK_EVENTS.map((e) => e.value).filter((v) => set.has(v))
}

async function save() {
  error.value = ''
  urlError.value = ''
  const u = url.value.trim()
  let parsed: URL | null = null
  try {
    parsed = new URL(u)
  } catch {
    parsed = null
  }
  if (!parsed || !/^https?:$/.test(parsed.protocol)) {
    urlError.value = __('Enter a full address that starts with https:// (or http:// for a local test).')
    return
  }
  if (!events.value.length) {
    error.value = __('Pick at least one event.')
    return
  }
  saving.value = true
  try {
    const webhook: Record<string, any> = { url: u, events: events.value, is_active: active.value ? 1 : 0, scope: props.hook?.scope || 'Workspace' }
    if (props.hook) webhook.name = props.hook.name
    const r = await api.post<{ webhook: Webhook; secret?: string }>('integrations.save_webhook', { webhook })
    emit('saved', r)
    emit('update:open', false)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <UiDialog :open="open" :title="hook ? __('Edit webhook') : __('Add webhook')" size="md" data-testid="webhook-dialog" @update:open="(v: boolean) => emit('update:open', v)">
    <form class="grid gap-4" novalidate @submit.prevent="save">
      <div :class="urlError ? 'has-error' : ''">
        <label class="form-label" for="wh-url">{{ __('Address that receives events') }}</label>
        <input id="wh-url" v-model="url" class="form-input" type="url" inputmode="url" autocomplete="off" spellcheck="false" placeholder="https://example.com/hooks/benchpress" data-testid="webhook-url" :aria-invalid="urlError ? 'true' : undefined" />
        <p v-if="urlError" class="form-error" data-testid="webhook-url-error">{{ urlError }}</p>
      </div>
      <fieldset class="grid gap-2">
        <legend class="form-label">{{ __('Events') }}</legend>
        <UiCheckbox v-for="e in WEBHOOK_EVENTS" :key="e.value" :model-value="events.includes(e.value)" :label="__(e.label)" :data-testid="'webhook-event-' + e.value" @update:model-value="(v: boolean | 'indeterminate') => toggle(e.value, v)" />
      </fieldset>
      <UiSwitch v-model="active" :label="__('Send events to this address')" data-testid="webhook-active" />
      <p v-if="error" role="alert" class="form-error" data-testid="webhook-error">{{ error }}</p>
      <div class="flex flex-wrap justify-end gap-2">
        <button type="button" class="btn btn-outline max-lg:min-h-11" @click="emit('update:open', false)">{{ __('Cancel') }}</button>
        <button type="submit" class="btn btn-primary max-lg:min-h-11" :disabled="saving" data-testid="webhook-save">{{ hook ? __('Save') : __('Add webhook') }}</button>
      </div>
    </form>
  </UiDialog>
</template>
