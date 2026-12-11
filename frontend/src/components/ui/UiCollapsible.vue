<script setup lang="ts">
// UiCollapsible: a button that shows and hides one region (plan 40 T-17, wave 1b; 31 section 2.5.2).
// Reka: https://reka-ui.com/docs/components/collapsible
//   parts: CollapsibleRoot, CollapsibleTrigger, CollapsibleContent
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/
// Keyboard: Enter or Space on the trigger opens and closes the region; Tab then moves into it.
//
//   <UiCollapsible v-model:open="open" :label="__('About this meeting')" data-testid="details-toggle"
//                  content-testid="details-text">{{ description }}</UiCollapsible>
//
// The trigger carries aria-expanded and aria-controls (Reka). Attributes (data-testid) go to the trigger, the
// element that does the job; `contentTestid` goes to the region. The `trigger` slot replaces the label
// ({ open }); the chevron stays and turns when open (a transform only, which reduced motion ends at once).
// `quiet` is a text button in the accent text colour; `row` is a full-width row in ink with the chevron at the end.
// The region is removed when closed unless `keepMounted` (then it is hidden="until-found", so find-in-page opens it).
import { useAttrs } from 'vue'
import { CollapsibleContent, CollapsibleRoot, CollapsibleTrigger } from 'reka-ui'
import type { UiSize } from './types'

defineOptions({ name: 'UiCollapsible', inheritAttrs: false })
withDefaults(
  defineProps<{
    label?: string
    defaultOpen?: boolean
    disabled?: boolean
    variant?: 'quiet' | 'row'
    size?: UiSize
    keepMounted?: boolean
    contentTestid?: string
  }>(),
  { variant: 'quiet', size: 'md', keepMounted: false },
)
const open = defineModel<boolean>('open')
const attrs = useAttrs()
</script>

<template>
  <CollapsibleRoot v-model:open="open" :default-open="defaultOpen" :disabled="disabled" :unmount-on-hide="!keepMounted" class="ui-collapsible">
    <template #default="{ open: isOpen }">
      <CollapsibleTrigger
        v-bind="attrs"
        class="inline-flex items-center gap-1.5 rounded-control text-sm font-medium transition-colors duration-micro disabled:cursor-not-allowed disabled:opacity-40"
        :class="[
          size === 'touch' || size === 'lg' ? 'min-h-11' : 'min-h-9 [@media(pointer:coarse)]:min-h-11',
          variant === 'row' ? 'w-full justify-between text-start text-ink hover:bg-sunk px-2' : 'text-accent-text hover:underline',
        ]"
      >
        <slot name="trigger" :open="isOpen">{{ label }}</slot>
        <span
          class="lucide-chevron-down size-4 shrink-0 motion-safe:transition-transform motion-safe:duration-micro"
          :class="isOpen ? 'rotate-180' : ''"
          aria-hidden="true"
        ></span>
      </CollapsibleTrigger>
      <CollapsibleContent :data-testid="contentTestid" class="ui-collapsible-content">
        <slot :open="isOpen" />
      </CollapsibleContent>
    </template>
  </CollapsibleRoot>
</template>
