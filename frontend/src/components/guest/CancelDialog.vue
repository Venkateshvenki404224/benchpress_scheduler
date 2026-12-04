<script setup lang="ts">
// 'Cancel this booking?' dialog (owner fe2, T-34) on UiDialog (reka-ui). The reason is optional and plain text
// (max 1000). Nothing is sent until the button is pressed; the parent does the POST and shows `error`.
//   <CancelDialog v-model:open="o" :busy="b" :error="e" @confirm="(reason) => cancel(reason)" />
import { ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiDialog } from '@/components/ui'

const props = defineProps<{ open: boolean; busy?: boolean; error?: string; title?: string }>()
const emit = defineEmits<{ 'update:open': [boolean]; confirm: [string] }>()
const reason = ref('')
watch(
  () => props.open,
  (o) => o && (reason.value = ''),
)
</script>

<template>
  <UiDialog
    :open="open"
    :title="title || __('Cancel this booking?')"
    size="sm"
    icon="lucide-calendar-x"
    tone="danger"
    role="alertdialog"
    data-testid="cancel-dialog"
    @update:open="(v: boolean) => !busy && emit('update:open', v)"
  >
    <p class="text-sm text-ink-muted">{{ __('The host is told, and the time is freed for someone else.') }}</p>
    <label for="cancel-reason" class="form-label mt-4">{{ __('Reason') }} <span class="font-normal text-ink-muted">({{ __('optional') }})</span></label>
    <textarea
      id="cancel-reason"
      v-model="reason"
      rows="3"
      maxlength="1000"
      class="form-textarea w-full text-base"
      data-testid="cancel-reason"
    ></textarea>
    <p v-if="error" class="form-error mt-2" role="alert" data-testid="cancel-error">{{ error }}</p>
    <template #actions>
      <button type="button" class="btn btn-outline min-h-11" :disabled="busy" data-testid="cancel-keep" @click="emit('update:open', false)">{{ __('Keep booking') }}</button>
      <button type="button" class="btn btn-danger min-h-11" :disabled="busy" data-testid="cancel-confirm" @click="emit('confirm', reason.trim())">
        {{ busy ? __('Cancelling') : __('Cancel booking') }}
      </button>
    </template>
  </UiDialog>
</template>
