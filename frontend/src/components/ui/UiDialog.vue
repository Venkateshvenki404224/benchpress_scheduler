<script setup lang="ts">
// UiDialog: a modal dialog for a task (a form, a picker, a copy-once secret). A yes/no question about a
// destructive or hard-to-undo action is UiAlertDialog, not this.
// Reka: https://reka-ui.com/docs/components/dialog
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
// Keyboard: Focus moves into the dialog (the first focusable element, or the one with v-focus / autofocus); Tab and
//   Shift+Tab stay inside; Escape and a click on the backdrop close it unless `dismissible` is false; focus returns
//   to the element that opened it.
//   <UiDialog v-model:open="open" :title="__('Invite a host')" data-testid="invite-dialog">
//     ... form ...
//     <template #actions><UiButton variant="primary" :label="__('Send invite')" @click="send" /></template>
//   </UiDialog>
// Props kept from the first kit: open, title, size (sm 384 px, md 512, lg 672, xl and 2xl 768), dismissible,
//   showClose, role ('alertdialog' only for pages not yet on UiAlertDialog), icon (a lucide-* class beside the
//   title), tone (colours the icon: danger and warning carry meaning; the rest stay quiet). New: description.
// Added 12 Dec 2026: size 'wide' (64 rem, for a two-column form such as an assignment rule). Added 11 Dec 2026 for
//   the Settings dialog: size 'screen' (up to 72 rem wide and nearly the window's height, the
//   body scrolls inside, not the backdrop) and `bare` (no header row and no body padding: the slot lays out the whole
//   panel; the title and description stay for assistive technology, visually hidden, and the Close button sits at
//   the top inline end).
// Attributes (data-testid ...) land on the dialog panel (role=dialog).
import { computed } from 'vue'
import { DialogClose, DialogContent, DialogDescription, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import UiButton from './UiButton.vue'

defineOptions({ name: 'UiDialog', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    open: boolean
    title?: string
    description?: string
    size?: 'sm' | 'md' | 'lg' | 'xl' | '2xl' | 'wide' | 'screen'
    bare?: boolean
    dismissible?: boolean
    showClose?: boolean
    role?: 'dialog' | 'alertdialog'
    icon?: string
    tone?: 'primary' | 'warning' | 'danger' | 'info' | 'success'
  }>(),
  {
    title: undefined,
    description: undefined,
    size: 'md',
    dismissible: true,
    showClose: true,
    role: 'dialog',
    icon: undefined,
    tone: 'primary',
  },
)
const emit = defineEmits<{ 'update:open': [boolean]; close: [] }>()

const WIDTH = { sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-3xl', '2xl': 'max-w-3xl', wide: 'max-w-5xl', screen: 'max-w-6xl' } as const
const ICON_TONE = {
  primary: 'text-ink-2',
  info: 'text-ink-2',
  success: 'text-ok',
  warning: 'text-warn',
  danger: 'text-danger',
} as const
const width = computed(() => WIDTH[props.size])
const screen = computed(() => props.size === 'screen')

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
      <!-- The backdrop scrolls (Reka's scrollable-overlay pattern), so a tall dialog fits at 390 and 768 px. -->
      <DialogOverlay
        class="fixed inset-0 z-modal flex justify-center bg-scrim"
        :class="screen ? 'items-center p-2 sm:p-6' : size === 'wide' ? 'items-start overflow-y-auto px-4 py-4 sm:py-8' : 'items-start overflow-y-auto px-4 py-10 sm:py-16'"
      >
        <DialogContent
          v-bind="description ? $attrs : { 'aria-describedby': undefined, ...$attrs }"
          :role="role"
          class="relative w-full rounded-surface border border-line bg-paper-2 text-ink shadow-2 outline-none motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
          :class="[width, screen ? 'flex h-[calc(100dvh-1rem)] flex-col overflow-hidden sm:h-[min(52rem,calc(100dvh-3rem))]' : '']"
          @escape-key-down="guard"
          @pointer-down-outside="guard"
          @interact-outside="guard"
        >
          <template v-if="bare">
            <DialogTitle v-if="title" class="sr-only">{{ title }}</DialogTitle>
            <DialogDescription v-if="description" class="sr-only">{{ description }}</DialogDescription>
            <slot />
            <!-- After the slot in the DOM, so focus goes into the panel's own content first; shown at the top inline end. -->
            <DialogClose v-if="showClose && dismissible" as-child>
              <UiButton variant="quiet" size="sm" icon="lucide-x" class="absolute end-3 top-3 z-10 text-ink-2" :aria-label="__('Close')" data-testid="dialog-close" />
            </DialogClose>
          </template>
          <div v-if="!bare && (title || (showClose && dismissible))" class="flex items-start gap-3 px-5 pt-5">
            <span v-if="icon" class="mt-0.5 size-5 shrink-0" :class="[icon, ICON_TONE[tone]]" aria-hidden="true"></span>
            <div class="min-w-0 flex-1">
              <DialogTitle v-if="title" class="text-lg font-semibold text-ink">{{ title }}</DialogTitle>
              <DialogDescription v-if="description" class="mt-1 text-sm text-ink-2">{{ description }}</DialogDescription>
            </div>
            <DialogClose v-if="showClose && dismissible" as-child>
              <UiButton variant="quiet" size="sm" icon="lucide-x" class="-me-2 -mt-1 text-ink-2" :aria-label="__('Close')" />
            </DialogClose>
          </div>
          <div v-if="!bare" class="px-5 pb-5 pt-4">
            <slot />
            <div v-if="$slots.actions" class="mt-6 flex flex-wrap items-center justify-end gap-2">
              <slot name="actions" />
            </div>
          </div>
        </DialogContent>
      </DialogOverlay>
    </DialogPortal>
  </DialogRoot>
</template>
