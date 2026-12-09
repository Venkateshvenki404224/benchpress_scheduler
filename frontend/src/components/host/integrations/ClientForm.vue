<script setup lang="ts">
// Admin client form. The client ID is shown (it is public); the secret is write-only and always starts empty.
// Google: client id + secret. Zoho: data centre + client id + secret.
import { computed, ref } from 'vue'
import { __ } from '@/i18n'
import { UiSelect } from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { ZOHO_DCS, type Card } from './state'
import SetupLinks from './SetupLinks.vue'

const props = defineProps<{ card: Card }>()
const emit = defineEmits<{ saved: [Card] }>()

const clientId = ref(props.card.client_id || '')
const clientSecret = ref('')
const dc = ref(props.card.dc || 'com')
const saving = ref(false)
const error = ref('')
const isZoho = computed(() => props.card.provider === 'zoho')
const saved = computed(() => props.card.state !== 'not_configured')
const dcOptions = ZOHO_DCS.map((d) => ({ value: d.value, label: d.label }))

async function save() {
  error.value = ''
  if (!clientId.value.trim() || !clientSecret.value.trim()) {
    error.value = __('Enter both the client ID and the client secret.')
    return
  }
  saving.value = true
  try {
    const args: Record<string, any> = { client_id: clientId.value.trim(), client_secret: clientSecret.value.trim() }
    if (isZoho.value) args.dc = String(dc.value)
    const card = await api.post<Card>(isZoho.value ? 'integrations.save_zoho_client' : 'integrations.save_google_client', args)
    clientId.value = card?.client_id || clientId.value
    clientSecret.value = ''
    toast.success(__('Keys saved'))
    emit('saved', card)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form class="grid gap-3" autocomplete="off" :data-testid="'client-form-' + card.provider" @submit.prevent="save">
    <SetupLinks v-if="card.provider === 'google' || card.provider === 'zoho'" :provider="card.provider" :dc="String(dc)" />
    <UiSelect v-if="isZoho" v-model="dc" :label="__('Data centre')" :options="dcOptions" :help="__('Use the region of the Zoho account your customer signs in with.')" data-testid="zoho-dc" />
    <div>
      <label class="form-label" :for="'cid-' + card.provider">{{ __('Client ID') }}</label>
      <input :id="'cid-' + card.provider" v-model="clientId" class="form-input" type="text" autocomplete="off" spellcheck="false" data-testid="client-id" />
    </div>
    <div>
      <label class="form-label" :for="'csec-' + card.provider">{{ __('Client secret') }}</label>
      <input :id="'csec-' + card.provider" v-model="clientSecret" class="form-input" type="password" autocomplete="new-password" spellcheck="false" :placeholder="saved ? __('A secret is saved. Type a new one to replace it.') : ''" data-testid="client-secret" />
      <p class="form-help">{{ __('The secret is write-only. It is never shown again after you save.') }}</p>
    </div>
    <p v-if="error" role="alert" class="form-error" data-testid="client-error">{{ error }}</p>
    <div>
      <button type="submit" class="btn btn-primary max-lg:min-h-11" :disabled="saving" data-testid="client-save">
        <span v-if="saving" class="lucide-loader-circle size-4 animate-spin" aria-hidden="true"></span>{{ saved ? __('Replace keys') : __('Save keys') }}
      </button>
    </div>
  </form>
</template>
