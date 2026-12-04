<script setup lang="ts">
// Popover on reka-ui's Popover parts (design notes §6.3). Esc and outside click close it and focus returns to the trigger.
//   <UiPopover v-model:open="open" title="Add to calendar" width="trigger">
//     <template #trigger="{ open }"><button class="btn btn-outline">Add</button></template>
//     ...content...
//   </UiPopover>
// `sheet` makes it full width (screen minus 8 px margins) and roomier below 640 px; it is not a true bottom sheet
// because reka positions the content with a transformed wrapper. Not for confirmations (use UiDialog).
import { computed } from 'vue'
import { PopoverContent, PopoverPortal, PopoverRoot, PopoverTrigger } from 'reka-ui'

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
  { side: 'bottom', align: 'start', offset: 6, width: 'auto', modal: false },
)
const open = defineModel<boolean>('open', { default: false })
const widthStyle = computed(() =>
  props.width === 'trigger' ? { width: 'var(--reka-popover-trigger-width)' } : typeof props.width === 'number' ? { width: props.width + 'px' } : {},
)
</script>

<template>
  <PopoverRoot v-model:open="open" :modal="modal">
    <PopoverTrigger as-child>
      <slot name="trigger" :open="open" />
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        :side="side"
        :align="align"
        :side-offset="offset"
        :collision-padding="8"
        :aria-label="title"
        class="z-[58] max-h-[min(320px,var(--reka-popover-content-available-height))] max-w-[min(360px,calc(100vw-1rem))] overflow-auto rounded-md border border-line bg-surface p-3 text-ink shadow-bc-raised motion-safe:animate-bc-in focus-visible:outline-none"
        :class="[
          sheet ? 'max-sm:w-[calc(100vw-1rem)] max-sm:max-w-none max-sm:p-4' : '',
          contentClass,
        ]"
        :style="widthStyle"
      >
        <slot />
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>
