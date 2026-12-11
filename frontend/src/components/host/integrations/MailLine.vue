<script setup lang="ts">
// Booking email line (ux spec 44 section 6.9; Integrations and Settings): where the person's booking emails come from.
// The sentence comes from the server. "Send from my Gmail" starts Google's own sign-in; "Stop sending from my Gmail"
// asks first through UiAlertDialog (section 9, row 9) and shows no toast: the line changes back. Without Google keys
// there is no button that would fail: the line says Google is not set up, and a host (`waiting`) also reads who is
// needed, without a name (plan 40 D-30). `keysNote` false leaves those lines out where the card around the line
// already says the keys are missing (Integrations, 48 M8), so the same fact is not said twice.
import { ref } from 'vue'
import { __ } from '@/i18n'
import { UiAlertDialog, UiButton, UiTooltip } from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { connection } from '@/stores/ui'
import type { MailState } from './state'

withDefaults(defineProps<{ mail: MailState; googleReady: boolean; waiting?: boolean; showHeading?: boolean; divided?: boolean; keysNote?: boolean }>(), {
  waiting: false,
  keysNote: true,
  showHeading: true,
  divided: true,
})
const emit = defineEmits<{ changed: [MailState] }>()
const busy = ref(false)
const asking = ref(false)
const stopError = ref('')
const stopBody = () => __("Booking emails go out from the workspace's email account again. To send from Gmail later, you sign in with Google again.")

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
function ask() {
  stopError.value = ''
  asking.value = true
}
async function disconnect() {
  busy.value = true
  stopError.value = ''
  try {
    emit('changed', await api.post<MailState>('integrations.disconnect_mail', {}))
    asking.value = false
  } catch (e) {
    stopError.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="grid gap-2" :class="divided ? 'border-t border-line pt-4' : ''" data-testid="mail-line" :data-mail-state="mail.state">
    <p v-if="showHeading" class="text-sm font-semibold text-ink">{{ __('Booking email') }}</p>
    <p class="text-sm text-ink">{{ mail.line }}<span v-if="mail.address && !mail.line.includes(mail.address)" class="font-semibold"> {{ mail.address }}</span></p>
    <template v-if="keysNote && !googleReady && mail.state !== 'host_mailbox'">
      <p class="text-sm text-ink-2" data-testid="mail-not-ready">{{ __('Google is not set up for this workspace yet.') }}</p>
      <p v-if="waiting" class="text-sm text-ink-2" data-testid="mail-waiting">{{ __('Waiting for a Scheduler admin in your workspace to add the Google keys.') }}</p>
    </template>
    <div class="flex flex-wrap gap-2">
      <UiTooltip v-if="mail.state !== 'host_mailbox' && googleReady" :text="connection.offline ? __('You are offline.') : undefined" :disabled="!connection.offline">
        <UiButton size="sm" :label="__('Send from my Gmail')" :loading="busy" :disabled="connection.offline" data-testid="mail-connect" @click="connect" />
      </UiTooltip>
      <UiButton v-else-if="mail.state === 'host_mailbox'" size="sm" variant="danger" :label="__('Stop sending from my Gmail')" data-testid="mail-disconnect" @click="ask" />
    </div>

    <UiAlertDialog
      v-model:open="asking"
      :title="__('Stop sending from your Gmail?')"
      :description="stopBody()"
      :confirm-label="__('Stop sending')"
      :cancel-label="__('Keep sending from Gmail')"
      :loading="busy"
      confirm-testid="mail-disconnect-confirm"
      cancel-testid="mail-disconnect-keep"
      data-testid="mail-disconnect-dialog"
      @confirm="disconnect"
    >
      <p v-if="stopError" role="alert" class="text-sm font-medium text-danger" data-testid="mail-disconnect-error">{{ stopError }}</p>
    </UiAlertDialog>
  </div>
</template>
