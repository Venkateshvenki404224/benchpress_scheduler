<script setup lang="ts">
// UiToggleGroup: a row of toggle buttons, one or several pressed (plan 40 T-17, wave 1b; 31 section 2.5.2).
// Reka: https://reka-ui.com/docs/components/toggle-group
//   parts: ToggleGroupRoot, ToggleGroupItem
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/button/ (toggle buttons with aria-pressed, in a labelled group)
// Keyboard: Tab enters the group on the pressed item; arrows move between items; Enter or Space toggles; Tab leaves
//   the group. With :roving-focus="false" every item is its own Tab stop (a grid of slot buttons).
//
//   <UiToggleGroup v-model="clock" :label="__('Clock format')" :options="[{ value: '12', label: __('12h'), testid: 'clock-12' },
//                  { value: '24', label: __('24h'), testid: 'clock-24' }]" />
//
// `type="single"` (the default) keeps one item pressed: pressing the pressed item again does nothing, so the group
// is never empty (a segmented control). `type="multiple"` takes and gives an array. Look (app/DESIGN.md, Controls):
// `segmented` is the sunk track with the pressed item on paper-2, edge border and weight 600; `buttons` is a wrap of
// separate bordered buttons whose pressed item is the accent fill (slot times). Pressed is also aria-pressed, and the
// weight changes, so the state is never colour alone. Attributes (data-testid) go to the group; each item takes its
// own `testid`. The `item` slot replaces an item's content ({ option, pressed }).
import { computed } from 'vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import type { UiSize } from './types'

export interface UiToggleOption {
  value: string
  label: string
  /** Read in place of the label when the visible label is short (an icon or "12h"). */
  ariaLabel?: string
  icon?: string
  disabled?: boolean
  testid?: string
}

defineOptions({ name: 'UiToggleGroup' })
const props = withDefaults(
  defineProps<{
    modelValue?: string | string[] | null
    options: UiToggleOption[]
    /** The group's accessible name (required in practice: a group of toggles needs one). */
    label?: string
    type?: 'single' | 'multiple'
    variant?: 'segmented' | 'buttons'
    size?: UiSize
    orientation?: 'horizontal' | 'vertical'
    rovingFocus?: boolean
    disabled?: boolean
  }>(),
  { modelValue: null, type: 'single', variant: 'segmented', size: 'md', orientation: 'horizontal', rovingFocus: true },
)
const emit = defineEmits<{ 'update:modelValue': [string | string[]] }>()

const value = computed(() => (props.type === 'multiple' ? (Array.isArray(props.modelValue) ? props.modelValue : []) : (props.modelValue ?? undefined)))
function onUpdate(v: unknown) {
  if (props.type === 'multiple') return emit('update:modelValue', Array.isArray(v) ? v.map(String) : [])
  if (v === undefined || v === null || v === '') return // single: the pressed item stays pressed
  emit('update:modelValue', String(v))
}
const isPressed = (v: string) => (Array.isArray(value.value) ? value.value.includes(v) : value.value === v)

const height = computed(() => {
  if (props.size === 'touch') return 'min-h-11 min-w-11'
  const desk = props.size === 'sm' ? 'min-h-8 min-w-8' : props.size === 'lg' ? 'min-h-10 min-w-10' : 'min-h-9 min-w-9'
  return desk + ' [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:min-w-11'
})
</script>

<template>
  <ToggleGroupRoot
    :type="type"
    :model-value="value"
    :orientation="orientation"
    :roving-focus="rovingFocus"
    :disabled="disabled"
    :aria-label="label"
    class="ui-toggle-group inline-flex"
    :class="[
      orientation === 'vertical' ? 'flex-col' : 'flex-row',
      variant === 'segmented' ? 'gap-0.5 rounded-control bg-sunk p-0.5' : 'flex-wrap gap-2',
    ]"
    @update:model-value="onUpdate"
  >
    <ToggleGroupItem
      v-for="o in options"
      :key="o.value"
      :value="o.value"
      :disabled="o.disabled"
      :aria-label="o.ariaLabel"
      :data-testid="o.testid"
      class="inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-control border px-3 text-sm tabular-nums transition-colors duration-micro disabled:cursor-not-allowed disabled:opacity-40"
      :class="[
        height,
        variant === 'segmented'
          ? 'border-transparent text-ink-2 hover:text-ink data-[state=on]:border-edge data-[state=on]:bg-paper-2 data-[state=on]:font-semibold data-[state=on]:text-ink'
          : 'border-edge bg-paper-2 font-medium text-ink hover:bg-sunk data-[state=on]:border-accent data-[state=on]:bg-accent data-[state=on]:font-semibold data-[state=on]:text-accent-ink',
      ]"
    >
      <slot name="item" :option="o" :pressed="isPressed(o.value)">
        <span v-if="o.icon" :class="[o.icon, 'size-4 shrink-0']" aria-hidden="true"></span>{{ o.label }}
      </slot>
    </ToggleGroupItem>
  </ToggleGroupRoot>
</template>
