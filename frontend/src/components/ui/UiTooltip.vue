<script setup lang="ts">
// Tooltip on reka-ui's Tooltip parts (design notes §6.9). Shows on hover and keyboard focus, Escape dismisses.
// Never the only place a fact lives: a disabled reason must also exist as visible or sr-only text.
//   <UiTooltip text="Connect Google first"><button class="btn">Meet</button></UiTooltip>
// The default slot is the trigger (as-child) and must be focusable. For a disabled control wrap it in a
// focusable <span tabindex="0">. Each tooltip carries its own provider, so no App.vue setup is needed.
import { TooltipContent, TooltipPortal, TooltipProvider, TooltipRoot, TooltipTrigger } from 'reka-ui'

withDefaults(
  defineProps<{
    text?: string
    side?: 'top' | 'right' | 'bottom' | 'left'
    align?: 'start' | 'center' | 'end'
    delay?: number
    disabled?: boolean
  }>(),
  { side: 'top', align: 'center', delay: 400 },
)
</script>

<template>
  <slot v-if="disabled || (!text && !$slots.content)" />
  <TooltipProvider v-else :delay-duration="delay" :skip-delay-duration="200">
    <TooltipRoot>
      <TooltipTrigger as-child><slot /></TooltipTrigger>
      <TooltipPortal>
        <TooltipContent
          :side="side"
          :align="align"
          :side-offset="6"
          :collision-padding="8"
          class="z-[60] max-w-[240px] rounded-md bg-ink px-2.5 py-1.5 text-xs font-semibold text-surface shadow-bc-raised motion-safe:animate-bc-in"
        >
          <slot name="content">{{ text }}</slot>
        </TooltipContent>
      </TooltipPortal>
    </TooltipRoot>
  </TooltipProvider>
</template>
