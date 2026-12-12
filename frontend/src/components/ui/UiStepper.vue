<script setup lang="ts">
// UiStepper: an ordered list of steps, each with its state in words and an icon, and one action (plan 40 D-08, T-17,
// wave 1b; 31 section 2.5.2). Used by "Set up the workspace" (admin) and "Get ready" (host).
// Reka: https://reka-ui.com/docs/components/stepper
//   parts: StepperRoot (vertical, non-linear, no announcement), StepperItem, StepperIndicator, StepperTitle,
//   StepperDescription. No StepperTrigger: a step is not a button and there is no next or previous.
// APG: none (a list of steps with states, not a widget; each step's action is a UiLink or UiButton)
//   WAI: https://www.w3.org/WAI/tutorials/forms/multi-page/ (steps and their states)
// Keyboard: None of its own. Tab moves through each step's action; Enter follows it.
//
//   <UiStepper :steps="steps" :label="__('Set up the workspace')" data-testid="setup-checklist">
//     <template #action-email><UiLink to="/integrations">{{ __('Add keys') }}</UiLink></template>
//     <template #detail="{ step }"><p>{{ whoLine(step) }}</p></template>
//   </UiStepper>
//
// It has no wizard behaviour: steps can be done in any order, nothing is locked, nothing moves on by itself. States:
// `done` (check), `current` (the next one to do, aria-current="step"), `waiting` (to do, or waiting on someone else),
// `skipped` (an optional step not done; a short bar). Each state is shown as an icon plus a word ("Done", "To do",
// "Waiting", "Skipped", or the step's own `stateLabel`), so it is never colour alone. The steps are an <ol> inside Reka's
// role="group", which takes `label`, so the step numbers are read; the visible number sits in the indicator.
// Attributes (data-testid) go to the list. Each step
// takes `testid` (on its <li>) and gets data-state = its state, or `dataState` when the screen needs its own word.
// Slots per step: `action-<key>` (or the shared `action`, { step, index }) and `detail` ({ step, index }) for extra lines.
import { computed } from 'vue'
import { StepperDescription, StepperIndicator, StepperItem, StepperRoot, StepperTitle } from 'reka-ui'
import { __ } from '@/i18n'

export type UiStepState = 'done' | 'current' | 'waiting' | 'skipped'
export interface UiStep {
  key: string
  title: string
  state: UiStepState
  /** The state in words, in place of the default word for `state`. */
  stateLabel?: string
  description?: string
  /** Shown after the title, e.g. "Optional". */
  note?: string
  testid?: string
  /** data-state on the step, when a screen's tests need their own word (e.g. "todo"); default: `state`. */
  dataState?: string
}

defineOptions({ name: 'UiStepper', inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    steps: UiStep[]
    /** The list's accessible name, e.g. the heading above it. Use `labelledby` when that heading has an id. */
    label?: string
    labelledby?: string
    /** Heading level of each step title. */
    titleAs?: 'h2' | 'h3' | 'h4' | 'p'
  }>(),
  { titleAs: 'h3' },
)

const WORDS: Record<UiStepState, () => string> = {
  done: () => __('Done'),
  current: () => __('To do'),
  waiting: () => __('Waiting'),
  skipped: () => __('Skipped'),
}
const ICONS: Record<UiStepState, string> = {
  done: 'lucide-check',
  current: 'lucide-circle',
  waiting: 'lucide-clock',
  skipped: 'lucide-minus',
}
// Colour backs the word and icon, never replaces them: ok for done, the accent text for the next step to do.
const TONES: Record<UiStepState, string> = {
  done: 'text-ok',
  current: 'text-accent-text',
  waiting: 'text-ink-2',
  skipped: 'text-ink-2',
}
const word = (s: UiStep) => s.stateLabel || WORDS[s.state]()

// Reka's model is the current step's position; with no current step none is marked.
const currentStep = computed(() => props.steps.findIndex((s) => s.state === 'current') + 1 || 0)
</script>

<template>
  <StepperRoot
    :model-value="currentStep"
    orientation="vertical"
    :linear="false"
    :announce="false"
    :aria-label="labelledby ? undefined : label"
    :aria-labelledby="labelledby"
    class="ui-stepper"
  >
    <ol v-bind="$attrs" class="flex flex-col">
      <StepperItem
        v-for="(s, i) in steps"
        :key="s.key"
        as="li"
        :step="i + 1"
        :completed="s.state === 'done'"
        :data-state="s.dataState || s.state"
        :aria-current="s.state === 'current' ? 'step' : undefined"
        :data-testid="s.testid"
        class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 border-b border-line py-3 last:border-b-0"
      >
        <StepperIndicator
          aria-hidden="true"
          class="mt-px flex size-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums"
          :class="
            s.state === 'current'
              ? 'border-accent text-accent-text'
              : s.state === 'done'
                ? 'border-line bg-sunk text-ink-2'
                : 'border-line text-ink-2'
          "
          >{{ i + 1 }}</StepperIndicator
        >
        <div class="min-w-0">
          <div class="flex flex-wrap items-baseline gap-x-2 gap-y-1">
            <StepperTitle :as="titleAs" class="text-sm font-semibold text-ink">{{ s.title }}</StepperTitle>
            <span v-if="s.note" class="text-xs text-ink-2">{{ s.note }}</span>
            <span class="ms-auto inline-flex items-center gap-1 text-xs font-medium" :class="TONES[s.state]" data-step-state>
              <span :class="[ICONS[s.state], 'size-3.5 shrink-0']" aria-hidden="true"></span>{{ word(s) }}
            </span>
          </div>
          <StepperDescription v-if="s.description" class="mt-1 text-sm text-ink-2">{{ s.description }}</StepperDescription>
          <slot name="detail" :step="s" :index="i" />
          <div v-if="$slots['action-' + s.key] || $slots.action" class="mt-2 flex flex-wrap items-center gap-2">
            <slot :name="'action-' + s.key" :step="s" :index="i">
              <slot name="action" :step="s" :index="i" />
            </slot>
          </div>
        </div>
      </StepperItem>
    </ol>
  </StepperRoot>
</template>
