<script setup lang="ts">
// "Cancel this booking?" on the manage page (owner fe2, T-32; ux spec 44 §9 row 5, §7.1). Built on UiAlertDialog
// (Reka AlertDialog, APG alert dialog): focus starts on the safe button ("Keep booking"), Escape and the safe button
// close it with nothing done, the backdrop does nothing, focus returns to the button that opened it.
// The reason is optional plain text, at most 500 characters (the server's limit, api/public.py cancel_booking).
// Nothing is sent until the danger button is pressed; the parent does the POST, closes the dialog when it is done
// and shows `error` here on a failure (the dialog stays open and the typed reason is kept).
//   <CancelDialog v-model:open="o" :busy="b" :error="e" :who="hostNames" :pending="isRequest" @confirm="cancel" />
import { ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiAlertDialog, UiTextarea } from '@/components/ui'

const props = defineProps<{ open: boolean; busy?: boolean; error?: string; who?: string; pending?: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean]; confirm: [string] }>()

const REASON_MAX = 500
const reason = ref('')
watch(
  () => props.open,
  (o) => o && (reason.value = ''),
)
function setOpen(v: boolean) {
  if (!props.busy) emit('update:open', v)
}
</script>

<template>
  <UiAlertDialog
    :open="open"
    :title="pending ? __('Cancel this request?') : __('Cancel this booking?')"
    :description="__('{0} is told, and the time is free for someone else.', [who || __('The host')])"
    :confirm-label="pending ? __('Cancel request') : __('Cancel booking')"
    :cancel-label="pending ? __('Keep request') : __('Keep booking')"
    :loading="busy"
    confirm-testid="cancel-confirm"
    cancel-testid="cancel-keep"
    data-testid="cancel-dialog"
    @update:open="setOpen"
    @confirm="emit('confirm', reason.trim().slice(0, REASON_MAX))"
  >
    <UiTextarea
      v-model="reason"
      :label="__('Reason')"
      :help="__('Up to 500 characters.')"
      optional
      name="reason"
      :rows="3"
      size="touch"
      :maxlength="REASON_MAX"
      data-testid="cancel-reason"
    />
    <p v-if="error" class="mt-3 flex items-start gap-2 text-sm text-danger" role="alert" data-testid="cancel-error">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ error }}
    </p>
  </UiAlertDialog>
</template>
