<script setup lang="ts">
// Shows a webhook signing secret ONCE, right after it is created or rotated. The value lives only in this
// component's props while the dialog is open; the parent clears it on close.
import { __ } from '@/i18n'
import { UiDialog } from '@/components/ui'
import { copyText } from '@/components/host/eventtype/clipboard'
import { toast } from '@/lib/toast'

defineProps<{ open: boolean; secret: string }>()
const emit = defineEmits<{ 'update:open': [boolean] }>()

async function copy(text: string) {
  if (await copyText(text)) toast.success(__('Secret copied'))
  else toast.error(__('Could not copy. Select the secret and copy it yourself.'))
}
</script>

<template>
  <UiDialog :open="open" :title="__('Copy your signing secret')" icon="lucide-key-round" tone="warning" :dismissible="false" :show-close="false" size="md" data-testid="secret-dialog" @update:open="(v: boolean) => emit('update:open', v)">
    <p class="text-sm text-ink-muted">{{ __('This is the only time the secret is shown. Store it where your receiver can read it. If you lose it, rotate the secret to get a new one.') }}</p>
    <div class="mt-3 flex flex-wrap items-center gap-2">
      <input class="form-input min-w-0 flex-1 font-mono text-xs" readonly :value="secret" :aria-label="__('Signing secret')" data-testid="secret-value" @focus="($event.target as HTMLInputElement).select()" />
      <button type="button" class="btn btn-primary max-lg:min-h-11" data-testid="secret-copy" @click="copy(secret)"><span class="lucide-copy size-4" aria-hidden="true"></span>{{ __('Copy') }}</button>
    </div>
    <template #actions>
      <button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="secret-done" @click="emit('update:open', false)">{{ __('I have saved it') }}</button>
    </template>
  </UiDialog>
</template>
