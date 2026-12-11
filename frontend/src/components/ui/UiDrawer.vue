<script setup lang="ts">
// UiDrawer: a modal sheet from the side or the bottom: the navigation below 1024 px, the booking detail, "What hosts
// do next". Built on Reka Dialog, not Reka Drawer: no swipe gestures, the APG modal dialog contract (plan 40 D-10).
// Reka: https://reka-ui.com/docs/components/dialog
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
// Keyboard: Focus moves into the sheet (the first focusable element, or where @open-auto-focus puts it); Tab and
//   Shift+Tab stay inside; Escape and a click on the backdrop close it; focus returns to the element that opened it.
//   <UiDrawer v-model:open="navOpen" side="start" size="sm" :title="__('Menu')" hide-title
//     :close-label="__('Close menu')" close-testid="sidebar-collapse" data-testid="nav-drawer"> ...nav... </UiDrawer>
//   <UiDrawer v-model:open="open" side="end" size="md" :title="__('What hosts do next')" data-testid="hosts-next-drawer">
// side: start | end (logical: they follow the reading direction) | left | right | bottom.
// size: sm 288 px (at most 85% of the screen) | md 400 px | lg 560 px; md and lg are full width below 640 px. A
//   bottom sheet is full width and at most 85% of the screen high.
// Slots: default (scrolls), #header (replaces the title row; keep a title for the accessible name), #footer (stays
//   in view). The dialog is named by `title`; `hide-title` keeps it for screen readers only.
// Attributes (data-testid ...) land on the sheet (role=dialog). Motion: slides in over 420 ms, at once under
//   reduced motion; nothing animates on close.
import { computed } from 'vue'
import { DialogClose, DialogContent, DialogDescription, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import { __ } from '@/i18n'
import UiButton from './UiButton.vue'

defineOptions({ name: 'UiDrawer', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    hideTitle?: boolean
    side?: 'start' | 'end' | 'left' | 'right' | 'bottom'
    size?: 'sm' | 'md' | 'lg'
    dismissible?: boolean
    showClose?: boolean
    closeLabel?: string
    closeTestid?: string
  }>(),
  {
    description: undefined,
    side: 'end',
    size: 'md',
    dismissible: true,
    showClose: true,
    closeLabel: undefined,
    closeTestid: undefined,
  },
)
const emit = defineEmits<{
  'update:open': [boolean]
  close: []
  openAutoFocus: [Event]
  closeAutoFocus: [Event]
}>()

// --ui-enter-from feeds the ui-enter keyframe (design/base.css): each side slides in from its own edge.
const SIDE = {
  start: 'inset-y-0 start-0 h-full border-e [--ui-enter-from:translateX(-100%)] rtl:[--ui-enter-from:translateX(100%)]',
  end: 'inset-y-0 end-0 h-full border-s [--ui-enter-from:translateX(100%)] rtl:[--ui-enter-from:translateX(-100%)]',
  left: 'inset-y-0 left-0 h-full border-r [--ui-enter-from:translateX(-100%)]',
  right: 'inset-y-0 right-0 h-full border-l [--ui-enter-from:translateX(100%)]',
  bottom: 'inset-x-0 bottom-0 max-h-[85vh] rounded-t-surface border-t [--ui-enter-from:translateY(100%)]',
} as const
const WIDTH = { sm: 'w-72 max-w-[85vw]', md: 'w-full sm:w-[25rem]', lg: 'w-full sm:w-[35rem]' } as const

const cls = computed(() => [
  'fixed z-modal flex flex-col border-line bg-paper text-ink shadow-2 outline-none',
  'motion-safe:animate-[ui-enter_var(--dur-long)_var(--ease-out)]',
  SIDE[props.side],
  props.side === 'bottom' ? '' : WIDTH[props.size],
])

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
      <DialogOverlay class="fixed inset-0 z-modal bg-scrim" />
      <DialogContent
        v-bind="description ? $attrs : { 'aria-describedby': undefined, ...$attrs }"
        :class="cls"
        @escape-key-down="guard"
        @pointer-down-outside="guard"
        @interact-outside="guard"
        @open-auto-focus="(e: Event) => emit('openAutoFocus', e)"
        @close-auto-focus="(e: Event) => emit('closeAutoFocus', e)"
      >
        <div class="flex items-start gap-3 border-b border-line px-4 py-3">
          <div class="min-w-0 flex-1" :class="hideTitle && !$slots.header ? 'visually-hidden' : ''">
            <slot name="header">
              <DialogTitle class="text-lg font-semibold text-ink">{{ title }}</DialogTitle>
              <DialogDescription v-if="description" class="mt-1 text-sm text-ink-2">{{ description }}</DialogDescription>
            </slot>
          </div>
          <DialogTitle v-if="$slots.header" class="visually-hidden">{{ title }}</DialogTitle>
          <DialogClose v-if="showClose && dismissible" as-child>
            <UiButton
              variant="quiet"
              size="touch"
              icon="lucide-x"
              class="-me-2 -my-1 ms-auto text-ink-2"
              :aria-label="closeLabel || __('Close')"
              :data-testid="closeTestid"
            />
          </DialogClose>
        </div>
        <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-4">
          <slot />
        </div>
        <div v-if="$slots.footer" class="flex flex-wrap items-center gap-2 border-t border-line px-4 py-3">
          <slot name="footer" />
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
