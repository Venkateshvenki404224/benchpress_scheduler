<script setup lang="ts">
// UiPopover: a small non-modal panel anchored to its trigger (a date filter, "Copy Monday to", add a date override).
// Not for confirmations (UiAlertDialog) or long forms (UiDialog, UiDrawer).
// Reka: https://reka-ui.com/docs/components/popover
//   parts: Popover (PopoverRoot unmountOnHide, PopoverTrigger as-child, PopoverPortal, PopoverContent)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/ (a non-modal dialog: role="dialog", named by `title`)
// Keyboard: Enter or Space on the trigger opens it and focus moves inside; Tab moves through its controls and may
//   leave it (non-modal); Escape or a click outside closes it and focus returns to the trigger.
//
//   <UiPopover v-model:open="open" :title="__('Add to calendar')" width="trigger">
//     <template #trigger="{ open }"><UiButton :label="__('Add')" /></template>
//     ...content...
//   </UiPopover>
//
// Props kept: side (bottom), align (start), offset (6), width ('auto' | 'trigger' | px), modal (false), title (the
//   dialog's accessible name), sheet (full width less 8 px each side and roomier below 640 px; not a true bottom
//   sheet), contentClass. The panel flips to the other side, then along its axis, when there is no room, and keeps
//   8 px from the viewport edge. Attributes land on the trigger through the slot's own element.
import { computed, ref } from 'vue'
import { PopoverContent, PopoverPortal, PopoverRoot, PopoverTrigger } from 'reka-ui'
import { trackOpenPopup } from './trackOpenPopup'

defineOptions({ name: 'UiPopover' })

const props = withDefaults(
  defineProps<{
    side?: 'top' | 'right' | 'bottom' | 'left'
    align?: 'start' | 'center' | 'end'
    offset?: number
    width?: 'auto' | 'trigger' | number
    modal?: boolean
    title?: string
    sheet?: boolean
    contentClass?: string
  }>(),
  { side: 'bottom', align: 'start', offset: 6, width: 'auto', modal: false, title: undefined, contentClass: undefined },
)
const open = defineModel<boolean>('open', { default: false })
const widthStyle = computed(() =>
  props.width === 'trigger' ? { width: 'var(--reka-popover-trigger-width)' } : typeof props.width === 'number' ? { width: props.width + 'px' } : {},
)

const content = ref()
trackOpenPopup(() => open.value, () => content.value)
</script>

<template>
  <PopoverRoot v-model:open="open" :modal="modal" :unmount-on-hide="true">
    <PopoverTrigger as-child>
      <slot name="trigger" :open="open" />
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        ref="content"
        :side="side"
        :align="align"
        :side-offset="offset"
        :avoid-collisions="true"
        :collision-padding="8"
        fallback-axis-side-direction="start"
        :aria-label="title"
        class="z-[calc(var(--z-modal)+1)] max-h-[min(30rem,var(--reka-popover-content-available-height))] max-w-[min(22.5rem,calc(100vw-1rem))] overflow-auto rounded-surface border border-line bg-paper-2 p-4 text-ink shadow-2 motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        :class="[sheet ? 'max-sm:w-[calc(100vw-1rem)] max-sm:max-w-none max-sm:p-5' : '', contentClass]"
        :style="widthStyle"
      >
        <slot />
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>
