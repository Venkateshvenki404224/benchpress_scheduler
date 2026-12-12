<script setup lang="ts">
// UiTooltip: a short hint for a control (an icon button's name, why an option is off). Never the only place a fact
// lives: a disabled reason also exists as visible or visually hidden text.
// Reka: https://reka-ui.com/docs/components/tooltip
//   parts: Tooltip (TooltipProvider, TooltipRoot, TooltipTrigger as-child, TooltipPortal, TooltipContent)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/
// Keyboard: Keyboard focus on the trigger shows it at once; Escape hides it; it never takes focus. A pointer shows it
//   after 800 ms of hover (WCAG 1.4.13: it stays while the pointer is over it and until Escape or the pointer leaves).
//
//   <UiTooltip :text="__('Connect Google first')"><UiButton :label="__('Meet')" /></UiTooltip>
//
// The default slot is the trigger and must be focusable; for a disabled control wrap it in a focusable element.
// Props kept: text, side (top), align (center), delay (hover delay in ms, 800), disabled (render only the slot).
// A `content` slot replaces the text. Each tooltip carries its own provider, so no App.vue setup is needed. It flips
// sides, then along its axis, when there is no room, and keeps 8 px from the viewport edge.
import { ref } from 'vue'
import { TooltipContent, TooltipPortal, TooltipProvider, TooltipRoot, TooltipTrigger } from 'reka-ui'
import { trackOpenPopup } from './trackOpenPopup'

defineOptions({ name: 'UiTooltip' })

withDefaults(
  defineProps<{
    text?: string
    side?: 'top' | 'right' | 'bottom' | 'left'
    align?: 'start' | 'center' | 'end'
    delay?: number
    disabled?: boolean
  }>(),
  { text: undefined, side: 'top', align: 'center', delay: 800 },
)

const open = ref(false)
const content = ref()
trackOpenPopup(() => open.value, () => content.value)
</script>

<template>
  <slot v-if="disabled || (!text && !$slots.content)" />
  <TooltipProvider v-else :delay-duration="delay" :skip-delay-duration="300">
    <TooltipRoot v-model:open="open">
      <TooltipTrigger as-child><slot /></TooltipTrigger>
      <TooltipPortal>
        <TooltipContent
          ref="content"
          :side="side"
          :align="align"
          :side-offset="6"
          :avoid-collisions="true"
          :collision-padding="8"
          fallback-axis-side-direction="start"
          class="z-tooltip max-w-60 rounded-control bg-ink px-2.5 py-1.5 text-xs font-medium text-paper shadow-2 motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        >
          <slot name="content">{{ text }}</slot>
        </TooltipContent>
      </TooltipPortal>
    </TooltipRoot>
  </TooltipProvider>
</template>
