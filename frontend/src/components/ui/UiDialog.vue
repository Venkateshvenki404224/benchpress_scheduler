<script setup lang="ts">
// Vristo modal on reka-ui's Dialog (components.md §2). Replaces frappe-ui's <Dialog> (same v-model:open, title,
// size, dismissible) and hand-made alert dialogs.
//   <UiDialog v-model:open="vitalsOpen" title="Record vitals" size="2xl"> ... </UiDialog>
//   <UiDialog :open="warning" title="Still there?" role="alertdialog" :dismissible="false" icon="lucide-timer"
//             tone="warning"> ... <template #actions><button v-focus class="btn btn-primary">Stay</button></template>
//   </UiDialog>
// Focus: reka-ui moves it into the dialog (the first focusable, or the element with v-focus / autofocus) and back
// to the opener on close; Tab is trapped. Esc and a click outside close it unless `dismissible` is false.
// Attributes (data-testid ...) land on the dialog panel.
import { computed } from 'vue'
import { DialogClose, DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'

defineOptions({ inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    open: boolean
    title?: string
    size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl'
    dismissible?: boolean
    showClose?: boolean
    role?: 'dialog' | 'alertdialog'
    icon?: string
    tone?: 'primary' | 'warning' | 'danger' | 'info' | 'success'
  }>(),
  { size: 'md', dismissible: true, showClose: true, role: 'dialog', tone: 'primary' },
)
const emit = defineEmits<{ 'update:open': [boolean]; close: [] }>()

const width = computed(
  () => ({ sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-3xl', '2xl': 'max-w-3xl' })[props.size],
)
const tileCls = computed(
  () =>
    ({
      primary: 'bg-primary-light text-primary-strong',
      warning: 'bg-bc-warning-bg text-bc-warning-ink',
      danger: 'bg-bc-danger-bg text-bc-danger-ink',
      info: 'bg-bc-info-bg text-bc-info-ink',
      success: 'bg-bc-success-bg text-bc-success-ink',
    })[props.tone],
)

function setOpen(v: boolean) {
  emit('update:open', v)
  if (!v) emit('close')
}
function guard(e: Event) {
  if (!props.dismissible) e.preventDefault()
}
</script>

<template>
  <DialogRoot :open="open" @update:open="setOpen">
    <DialogPortal>
      <!-- Scrollable overlay (reka-ui pattern): a tall dialog scrolls inside it at 768 px. -->
      <DialogOverlay
        class="fixed inset-0 z-bc-dialog flex items-start justify-center overflow-y-auto bg-backdrop/60 px-4 py-10 sm:py-16"
      >
        <DialogContent
          v-bind="$attrs"
          :role="role"
          :aria-describedby="undefined"
          class="modal-panel motion-safe:animate-bc-in"
          :class="width"
          @escape-key-down="guard"
          @pointer-down-outside="guard"
          @interact-outside="guard"
        >
          <div v-if="title" class="modal-header">
            <div class="flex min-w-0 items-center gap-3">
              <span v-if="icon" class="flex size-9 shrink-0 items-center justify-center rounded-full" :class="tileCls" aria-hidden="true">
                <span class="size-5" :class="icon"></span>
              </span>
              <DialogTitle class="modal-title truncate text-ink">{{ title }}</DialogTitle>
            </div>
            <DialogClose
              v-if="showClose && dismissible"
              class="header-btn size-8 bg-transparent"
              :aria-label="__('Close')"
            >
              <span class="lucide-x size-5" aria-hidden="true"></span>
            </DialogClose>
          </div>
          <div class="p-5">
            <slot />
            <div v-if="$slots.actions" class="mt-5 flex flex-wrap items-center justify-end gap-2">
              <slot name="actions" />
            </div>
          </div>
        </DialogContent>
      </DialogOverlay>
    </DialogPortal>
  </DialogRoot>
</template>
