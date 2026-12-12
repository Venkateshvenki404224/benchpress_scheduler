<script setup lang="ts">
// UiCoachMark: one step of a product tour, a small non-modal panel pointing at a part of the screen (owner, 11 Dec
// 2026: "Getting started" tours for hosts and admins). It is anchored to any element (`reference`), not to a trigger;
// with no element it sits near the top centre of the window. It never closes on a click outside: the person can use
// the screen while it is open (a step may ask them to do something). Escape or "End tour" ends the tour. It layers
// just under dialogs and menus (z-modal - 1): above the page, the sidebar and the header, but a menu or dialog the
// person opens during a step shows over it.
// Reka: https://reka-ui.com/docs/components/popover
//   parts: PopoverRoot (controlled, non-modal), PopoverAnchor with `reference` (any element or a virtual one),
//   PopoverPortal (`to`: the dialog the element sits in, so focus may enter it), PopoverContent
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/ (a non-modal dialog: role="dialog", named by its title
//   through aria-label, as Reka's content sets its own aria-labelledby; described by its text)
// Keyboard: focus moves to Next (or Done) when a step shows; Tab moves through End tour, Back and Next and may leave
//   the panel; Escape ends the tour.
//
//   <UiCoachMark :open="on" :reference="el" :title="__('Event types')" :step="2" :total="11"
//     :next-label="__('Next')" @next="next" @back="back" @end="end">{{ __('An event type is ...') }}</UiCoachMark>
//
// Props: open, reference (HTMLElement | null), title, step and total ("2 of 11"), side (bottom), align (center: where
//   along that side the panel lines up with the element; no element keeps it centred), nextLabel, backLabel,
//   endLabel, hint (a second, quieter line: "Do it now, or choose Next."), portalTo (an element; default body).
import { computed, nextTick, ref, useId, watch } from 'vue'
import { PopoverAnchor, PopoverContent, PopoverPortal, PopoverRoot } from 'reka-ui'
import UiButton from './UiButton.vue'

defineOptions({ name: 'UiCoachMark' })

const props = withDefaults(
  defineProps<{
    open: boolean
    reference?: HTMLElement | null
    title: string
    step: number
    total: number
    side?: 'top' | 'right' | 'bottom' | 'left'
    align?: 'start' | 'center' | 'end'
    nextLabel?: string
    backLabel?: string
    endLabel?: string
    hint?: string
    portalTo?: HTMLElement | null
  }>(),
  { reference: null, side: 'bottom', align: 'center', nextLabel: undefined, backLabel: undefined, endLabel: undefined, hint: undefined, portalTo: null },
)
const emit = defineEmits<{ next: []; back: []; end: [] }>()

const titleId = useId()
const bodyId = useId()
const nextBtn = ref<{ $el?: HTMLElement } | null>(null)

// No element: a point a third of the way down the window, centred, so the panel reads like a short note.
const centre = {
  getBoundingClientRect: () => {
    const x = window.innerWidth / 2
    const y = Math.round(window.innerHeight * 0.28)
    return { x, y, top: y, left: x, right: x, bottom: y, width: 0, height: 0, toJSON: () => ({}) } as DOMRect
  },
}
const anchor = computed(() => props.reference || centre)
// Below 768 px there is no room beside an element: a side placement goes below it instead (the panel is up to 22 rem).
const narrow = ref(typeof window !== 'undefined' && window.innerWidth < 768)
if (typeof window !== 'undefined') window.addEventListener('resize', () => (narrow.value = window.innerWidth < 768), { passive: true })
const side = computed(() => (!props.reference ? 'bottom' : narrow.value && (props.side === 'left' || props.side === 'right') ? 'bottom' : props.side))

function focusNext() {
  const el = nextBtn.value?.$el
  if (el && typeof el.focus === 'function') el.focus({ preventScroll: true })
}
watch(
  () => [props.open, props.step, props.reference] as const,
  async ([open]) => {
    if (!open) return
    await nextTick()
    window.setTimeout(focusNext, 30)
  },
)
</script>

<template>
  <PopoverRoot :open="open" :modal="false" @update:open="(v: boolean) => !v && emit('end')">
    <PopoverAnchor :reference="anchor" />
    <PopoverPortal :to="portalTo || 'body'">
      <PopoverContent
        :side="side"
        :align="reference ? align : 'center'"
        :side-offset="12"
        :avoid-collisions="true"
        :collision-padding="12"
        sticky="always"
        :aria-label="title"
        :aria-describedby="bodyId"
        data-coachmark=""
        data-testid="coachmark"
        class="z-[calc(var(--z-modal)-1)] w-[min(22rem,calc(100vw-1.5rem))] rounded-surface border border-line bg-paper-2 p-5 text-ink shadow-2 outline-none motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        @open-auto-focus.prevent="focusNext"
        @close-auto-focus.prevent
        @interact-outside.prevent
        @focus-outside.prevent
      >
        <p class="text-xs font-medium tabular-nums text-ink-2" data-testid="coachmark-count">{{ __('{0} of {1}', [step, total]) }}</p>
        <h2 :id="titleId" class="mt-1 text-md font-semibold text-ink" data-testid="coachmark-title">{{ title }}</h2>
        <div :id="bodyId" class="mt-2 grid gap-2 text-sm text-ink-2">
          <slot />
          <p v-if="hint" class="text-ink" data-testid="coachmark-hint">{{ hint }}</p>
        </div>
        <div class="mt-5 flex items-center gap-2">
          <UiButton variant="quiet" size="sm" class="-ms-3 me-auto" :label="endLabel || __('End tour')" data-testid="coachmark-end" @click="emit('end')" />
          <UiButton v-if="step > 1" size="sm" :label="backLabel || __('Back')" data-testid="coachmark-back" @click="emit('back')" />
          <UiButton ref="nextBtn" variant="primary" size="sm" :label="nextLabel || __('Next')" data-testid="coachmark-next" @click="emit('next')" />
        </div>
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>
