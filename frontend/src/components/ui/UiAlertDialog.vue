<script setup lang="ts">
// UiAlertDialog: asks before a destructive or hard-to-undo action (plan 40 section 8.4 rule 3). Focus starts on the
// safe button.
// Reka: https://reka-ui.com/docs/components/alert-dialog
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/
// Keyboard: Focus starts on Cancel (the safe choice); Tab and Shift+Tab stay inside; Escape cancels; a click on the
//   backdrop does nothing; focus returns to the element that opened it.
//   <UiAlertDialog v-model:open="asking" :title="__('Delete this webhook?')"
//     :description="__('Bookings stop being sent to {0}.', [hook.url])" :confirm-label="__('Delete webhook')"
//     :loading="deleting" confirm-testid="webhook-delete-confirm" data-testid="webhook-delete-dialog"
//     @confirm="remove" />
// The confirm button does not close the dialog: the page closes it (open = false) when the action is done, so a
// failure can stay on screen. Cancel and Escape close it and emit `cancel`. While `loading`, Escape is ignored.
// tone: danger (default; the confirm button is the danger variant) | primary (an action that is hard to undo but
//   not destructive). The default slot is for extra content, such as an optional message field.
// Attributes (data-testid ...) land on the dialog panel (role=alertdialog).
import { AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogOverlay, AlertDialogPortal, AlertDialogRoot, AlertDialogTitle } from 'reka-ui'
import { __ } from '@/i18n'
import UiButton from './UiButton.vue'

defineOptions({ name: 'UiAlertDialog', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    confirmLabel: string
    cancelLabel?: string
    tone?: 'danger' | 'primary'
    loading?: boolean
    loadingText?: string
    confirmDisabled?: boolean
    confirmTestid?: string
    cancelTestid?: string
  }>(),
  {
    description: undefined,
    cancelLabel: undefined,
    tone: 'danger',
    loadingText: undefined,
    confirmTestid: undefined,
    cancelTestid: undefined,
  },
)
const emit = defineEmits<{ 'update:open': [boolean]; confirm: []; cancel: [] }>()

function setOpen(v: boolean) {
  emit('update:open', v)
  if (!v) emit('cancel')
}
function onEscape(e: KeyboardEvent) {
  if (props.loading) e.preventDefault()
}
</script>

<template>
  <AlertDialogRoot :open="open" @update:open="setOpen">
    <AlertDialogPortal>
      <AlertDialogOverlay class="fixed inset-0 z-modal bg-scrim" />
      <!-- v-if: Reka's Portal always renders its children, so without it this wrapper stays in <body> while closed and an
           open UiDrawer's hideOthers marks it aria-hidden; the alert dialog then opens inside a hidden subtree
           (T-41 / ui-story step 13, booking sheet -> Cancel booking). -->
      <div v-if="open" class="pointer-events-none fixed inset-0 z-modal flex items-start justify-center overflow-y-auto px-4 py-10 sm:py-16">
        <AlertDialogContent
          v-bind="description ? $attrs : { 'aria-describedby': undefined, ...$attrs }"
          class="pointer-events-auto relative w-full max-w-md rounded-surface border border-line bg-paper-2 p-5 text-ink shadow-2 outline-none motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
          @escape-key-down="onEscape"
        >
          <AlertDialogTitle class="text-lg font-semibold text-ink">{{ title }}</AlertDialogTitle>
          <AlertDialogDescription v-if="description" class="mt-2 text-sm text-ink-2">{{ description }}</AlertDialogDescription>
          <div v-if="$slots.default" class="mt-4"><slot /></div>
          <div class="mt-6 flex flex-wrap items-center justify-end gap-2">
            <AlertDialogCancel as-child>
              <UiButton
                variant="secondary"
                :label="cancelLabel || __('Cancel')"
                :disabled="loading"
                :data-testid="cancelTestid"
              />
            </AlertDialogCancel>
            <UiButton
              :variant="tone === 'danger' ? 'danger' : 'primary'"
              :label="confirmLabel"
              :loading="loading"
              :loading-text="loadingText"
              :disabled="confirmDisabled"
              :data-testid="confirmTestid"
              @click="emit('confirm')"
            />
          </div>
        </AlertDialogContent>
      </div>
    </AlertDialogPortal>
  </AlertDialogRoot>
</template>
