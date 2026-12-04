<script setup lang="ts">
// Host mailbox line (Gmail sending). The text comes from the server; Connect / Disconnect act on the caller's own mailbox.
import { ref } from 'vue'
import { __ } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import type { MailState } from './state'

const props = defineProps<{ mail: MailState; googleReady: boolean }>()
const emit = defineEmits<{ changed: [MailState] }>()
const busy = ref(false)

async function connect() {
  busy.value = true
  try {
    const r = await api.post<{ url: string }>('integrations.begin_gmail_connect', {})
    if (r?.url) window.location.href = r.url
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
async function disconnect() {
  busy.value = true
  try {
    emit('changed', await api.post<MailState>('integrations.disconnect_mail', {}))
    toast.success(__('Mailbox removed'))
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="rounded-md border border-line bg-subtle p-3" data-testid="mail-line" :data-mail-state="mail.state">
    <p class="text-xs font-bold text-ink-faint">{{ __('Booking email') }}</p>
    <p class="mt-1 text-sm text-ink">{{ mail.line }}</p>
    <div class="mt-2 flex flex-wrap gap-2">
      <button v-if="props.mail.state !== 'host_mailbox'" type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="busy || !googleReady" data-testid="mail-connect" @click="connect">
        {{ __('Send from my Gmail') }}
      </button>
      <button v-else type="button" class="btn btn-outline-danger btn-sm max-lg:min-h-11" :disabled="busy" data-testid="mail-disconnect" @click="disconnect">{{ __('Stop sending from my Gmail') }}</button>
    </div>
    <p v-if="!googleReady && mail.state !== 'host_mailbox'" class="form-help">{{ __('An admin needs to add the Google keys first.') }}</p>
  </div>
</template>
