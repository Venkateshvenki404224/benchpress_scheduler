<script setup lang="ts">
// UiListbox: an always-visible list to pick one option, e.g. the new time in the reschedule dialog (plan 40 T-17,
// wave 1b; 31 section 2.5.2; REQ RK-07).
// Reka: https://reka-ui.com/docs/components/listbox
//   parts: ListboxRoot, ListboxContent, ListboxItem, ListboxItemIndicator
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/listbox/
// Keyboard: The list is one Tab stop. Up and Down move (with `columns` above 1, Left and Right also move to the
//   previous and next option, mirrored in right-to-left); Home and End jump to the first and last; typing jumps to a
//   match; Enter or Space picks the highlighted option. Disabled options are skipped.
//
//   <UiListbox v-model="chosen" :options="times" :label="__('Free times')" :columns="2" size="touch" data-testid="reschedule-times" />
//
// Picking the picked option again keeps it (the list never empties itself). The picked option is the accent fill
// with a check mark and weight 600 and aria-selected="true", so it is never colour alone. Attributes (data-testid)
// go to the role="listbox" element, the one that takes focus; each option takes its own `testid`. Option values are
// strings or numbers and come back with their type. The `option` slot replaces an option's content
// ({ option, selected }).
import { computed } from 'vue'
import { ListboxContent, ListboxItem, ListboxItemIndicator, ListboxRoot } from 'reka-ui'
import type { UiSize } from './types'

export interface UiListboxOption {
  value: string | number
  label: string
  /** A second, quieter line (e.g. "3 seats left"). */
  hint?: string
  disabled?: boolean
  testid?: string
}

defineOptions({ name: 'UiListbox', inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: string | number | null
    options: UiListboxOption[]
    /** The list's accessible name. Use `labelledby` instead when a visible heading names it. */
    label?: string
    labelledby?: string
    columns?: 1 | 2 | 3 | 4
    size?: UiSize
    disabled?: boolean
    loop?: boolean
  }>(),
  { modelValue: null, columns: 1, size: 'md', loop: false },
)
const emit = defineEmits<{ 'update:modelValue': [string | number] }>()
function onUpdate(v: unknown) {
  if (v === undefined || v === null) return // the picked option stays picked
  emit('update:modelValue', v as string | number)
}

// In a grid of options Left and Right are the visual previous and next; Reka's vertical list only knows Up and Down.
function onSideKey(e: KeyboardEvent) {
  if (props.columns < 2 || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') || e.altKey || e.ctrlKey || e.metaKey) return
  const list = e.currentTarget as HTMLElement
  const rtl = getComputedStyle(list).direction === 'rtl'
  const forward = (e.key === 'ArrowRight') !== rtl
  e.preventDefault()
  list.dispatchEvent(new KeyboardEvent('keydown', { key: forward ? 'ArrowDown' : 'ArrowUp', bubbles: false, cancelable: true }))
}

const grid = computed(() => ({ 1: 'grid-cols-1', 2: 'grid-cols-2', 3: 'grid-cols-2 sm:grid-cols-3', 4: 'grid-cols-2 sm:grid-cols-4' })[props.columns])
const height = computed(() =>
  props.size === 'touch' || props.size === 'lg' ? 'min-h-11' : props.size === 'sm' ? 'min-h-8 [@media(pointer:coarse)]:min-h-11' : 'min-h-9 [@media(pointer:coarse)]:min-h-11',
)
</script>

<template>
  <ListboxRoot
    :model-value="modelValue ?? undefined"
    :disabled="disabled"
    :loop="loop"
    orientation="vertical"
    selection-behavior="replace"
    class="ui-listbox"
    @update:model-value="onUpdate"
  >
    <ListboxContent
      v-bind="$attrs"
      :aria-label="labelledby ? undefined : label"
      :aria-labelledby="labelledby"
      class="grid gap-2 rounded-control"
      :class="grid"
      @keydown="onSideKey"
    >
      <ListboxItem
        v-for="o in options"
        :key="String(o.value)"
        :value="o.value"
        :disabled="o.disabled"
        :data-testid="o.testid"
        class="relative flex cursor-pointer flex-col items-center justify-center rounded-control border border-edge bg-paper-2 px-3 py-1 text-center text-sm font-medium tabular-nums text-ink transition-colors duration-micro hover:bg-sunk data-[disabled]:cursor-not-allowed data-[disabled]:opacity-40 data-[state=checked]:border-accent data-[state=checked]:bg-accent data-[state=checked]:font-semibold data-[state=checked]:text-accent-ink"
        :class="height"
      >
        <slot name="option" :option="o" :selected="modelValue === o.value">
          <span class="inline-flex items-center gap-1.5">
            <ListboxItemIndicator as-child><span class="lucide-check size-4 shrink-0" aria-hidden="true"></span></ListboxItemIndicator>
            <span>{{ o.label }}</span>
          </span>
          <span v-if="o.hint" class="text-xs font-normal">{{ o.hint }}</span>
        </slot>
      </ListboxItem>
    </ListboxContent>
  </ListboxRoot>
</template>
