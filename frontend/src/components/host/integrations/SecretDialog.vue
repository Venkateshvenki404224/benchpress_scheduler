<script setup lang="ts">
// Shows a webhook signing secret ONCE, right after it is created or rotated (ux spec 44 section 6.9). UiDialog with a
// UiForm: the secret in a read-only field, Copy (the button reads "Copied" for 4 s; a blocked clipboard selects the
// secret and says so, section 6.18), and "I have saved it" as the form's submit. Not dismissible by Escape or a click
// outside. The value lives only in this component's props while the dialog is open; the parent clears it on close.
import { ref, watch } from 'vue'
import { __ } from '@/i18n'
import { UiButton, UiDialog, UiForm, UiInput } from '@/components/ui'
import { copyText } from '@/components/host/eventtype/clipboard'

const props = defineProps<{ open: boolean; secret: string }>()
const emit = defineEmits<{ 'update:open': [boolean] }>()

const copied = ref(false)
const failed = ref(false)
let timer: number | undefined
watch(
  () => props.open,
  () => {
    copied.value = false
    failed.value = false
  },
)

async function copy() {
  window.clearTimeout(timer)
  if (await copyText(props.secret)) {
    failed.value = false
    copied.value = true
    timer = window.setTimeout(() => (copied.value = false), 4000)
    return
  }
  copied.value = false
  failed.value = true
  const el = document.querySelector<HTMLInputElement>('[data-testid="secret-value"]')
  el?.focus()
  el?.select()
}
</script>

<template>
  <UiDialog
    :open="open"
    :title="__('Copy your signing secret')"
    :description="__('This is the only time the secret is shown. Store it where your receiver can read it. If you lose it, rotate the secret to get a new one.')"
    icon="lucide-key-round"
    tone="warning"
    :dismissible="false"
    :show-close="false"
    size="md"
    data-testid="secret-dialog"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <UiForm :summary="false" class="grid gap-4" data-testid="secret-form" @submit="emit('update:open', false)">
      <div class="flex flex-wrap items-end gap-2">
        <div class="min-w-0 flex-1">
          <UiInput
            :model-value="secret"
            readonly
            class="font-mono text-xs"
            :label="__('Signing secret')"
            spellcheck="false"
            data-testid="secret-value"
            @focus="($event.target as HTMLInputElement).select()"
          />
        </div>
        <span aria-live="polite">
          <UiButton :icon="copied ? 'lucide-check' : 'lucide-copy'" :label="copied ? __('Copied') : __('Copy')" data-testid="secret-copy" @click="copy" />
        </span>
      </div>
      <p v-if="failed" role="status" class="text-sm text-ink-2" data-testid="secret-copy-failed">{{ __('Could not copy. Select the text and copy it yourself.') }}</p>
      <div class="flex justify-end">
        <UiButton type="submit" variant="primary" :label="__('I have saved it')" data-testid="secret-done" />
      </div>
    </UiForm>
  </UiDialog>
</template>
