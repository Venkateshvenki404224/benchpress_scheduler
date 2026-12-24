<script setup lang="ts">
// UiSelect: pick one value from a short list (times, durations, a calendar). Never a native <select>.
// Reka: https://reka-ui.com/docs/components/select
//   parts: Select (SelectRoot, SelectTrigger, SelectValue, SelectIcon, SelectPortal, SelectContent position popper,
//   SelectViewport, SelectGroup, SelectLabel, SelectSeparator, SelectItem, SelectItemText, SelectItemIndicator)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/combobox/examples/combobox-select-only/
// Keyboard: Enter, Space or Down opens the list; Up and Down move; typing jumps to a match; Home and End jump; Enter
//   or Space picks; Escape closes and focus stays on the trigger.
//
//   <UiSelect v-model="minutes" :options="times" :label="__('From')" data-testid="range-start" />
//
// Props kept: modelValue (string | number | null; Reka needs non-empty strings, so values are mapped here and mapped
//   back on emit), options ({label, value, disabled, disabledReason, group}), label, placeholder, size, disabled,
//   error, help, id, name. A disabled option with `disabledReason` shows it as a tooltip on hover and as hidden text
//   read with the option. Slots: `trigger-prefix`, `option` ({option, selected}).
// size: sm 32 px | md 36 px (host default) | lg 40 px | touch 44 px with 16 px text (guest default); any coarse
//   pointer gets 44 px. The list opens below (or above, when there is no room), 8 px from the viewport edge.
// Attributes (data-testid, aria-*, class) land on the trigger; the error line gets "<data-testid>-error".
// While the list is open the rest of the page is inert as well as aria-hidden (inertOutside.ts, T56-13).
import { computed, ref, useAttrs, useId } from 'vue'
import {
  SelectContent,
  SelectGroup,
  SelectIcon,
  SelectItem,
  SelectItemIndicator,
  SelectItemText,
  SelectLabel,
  SelectPortal,
  SelectRoot,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
  SelectViewport,
} from 'reka-ui'
import { boot } from '@/boot'
import UiTooltip from './UiTooltip.vue'
import { trackOpenPopup } from './trackOpenPopup'
import { inertOutsideWhileOpen } from './inertOutside'
import type { UiSize } from './types'

type Value = string | number | null
export interface UiSelectOption {
  label: string
  value: Value
  disabled?: boolean
  disabledReason?: string
  group?: string
}

defineOptions({ name: 'UiSelect', inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: Value
    options: UiSelectOption[]
    label?: string
    placeholder?: string
    size?: UiSize
    disabled?: boolean
    error?: string
    help?: string
    id?: string
    name?: string
  }>(),
  { modelValue: null, size: undefined, label: undefined, placeholder: undefined, error: undefined, help: undefined, id: undefined, name: undefined },
)
const emit = defineEmits<{ 'update:modelValue': [Value] }>()

const attrs = useAttrs()
const auto = useId()
const inputId = computed(() => props.id || 'ui-sel-' + auto)
const testid = computed(() => attrs['data-testid'] as string | undefined)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
const sz = computed<UiSize>(() => props.size || (boot.kind === 'guest' ? 'touch' : 'md'))

const key = (v: Value) => (v === null || v === undefined ? '__null__' : typeof v + ':' + v)
const current = computed(() => (props.modelValue === null || props.modelValue === undefined ? undefined : key(props.modelValue)))
const hasCurrent = computed(() => props.options.some((o) => key(o.value) === current.value))
function onPick(k: unknown) {
  const o = props.options.find((x) => key(x.value) === k)
  if (o) emit('update:modelValue', o.value)
}

const groups = computed(() => {
  const out: { name: string; items: UiSelectOption[] }[] = []
  for (const o of props.options) {
    const name = o.group ?? ''
    let g = out.find((x) => x.name === name)
    if (!g) out.push((g = { name, items: [] }))
    g.items.push(o)
  }
  return out
})
const selectedLabel = computed(() => props.options.find((o) => key(o.value) === current.value)?.label)

const open = ref(false)
const content = ref()
trackOpenPopup(() => open.value, () => content.value)
// T56-13: Reka hides the page from assistive technology while the list is open; inert also takes its links and
// buttons out of focus, so no focusable element sits inside an aria-hidden region (axe aria-hidden-focus).
inertOutsideWhileOpen(() => open.value, () => content.value)

const HEIGHT: Record<UiSize, string> = {
  sm: 'min-h-8 text-sm',
  md: 'min-h-9 text-sm',
  lg: 'min-h-10 text-sm',
  touch: 'min-h-11 text-md',
}
const ITEM: Record<UiSize, string> = { sm: 'min-h-8', md: 'min-h-8', lg: 'min-h-9', touch: 'min-h-11' }
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1.5" :data-invalid="error ? '' : undefined">
    <label v-if="label" :for="inputId" class="text-sm font-medium text-ink">{{ label }}</label>
    <SelectRoot v-model:open="open" :model-value="hasCurrent ? current : undefined" :disabled="disabled" :name="name" @update:model-value="onPick">
      <SelectTrigger
        :id="inputId"
        v-bind="$attrs"
        :data-size="sz"
        class="flex w-full min-w-0 items-center justify-between gap-2 rounded-control border border-edge bg-paper-2 px-3 py-1.5 text-start font-medium tabular-nums text-ink transition-colors duration-micro hover:bg-sunk data-[placeholder]:font-normal data-[placeholder]:text-ink-2 disabled:cursor-not-allowed disabled:bg-sunk disabled:text-ink-2 aria-[invalid=true]:border-danger active:border-ink-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:text-md"
        :class="HEIGHT[sz]"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
      >
        <span class="flex min-w-0 items-center gap-2">
          <slot name="trigger-prefix" />
          <SelectValue :placeholder="placeholder ?? __('Choose')" class="truncate"><template v-if="selectedLabel">{{ selectedLabel }}</template></SelectValue>
        </span>
        <SelectIcon class="shrink-0 text-ink-2"><span class="lucide-chevron-down size-4" aria-hidden="true"></span></SelectIcon>
      </SelectTrigger>
      <SelectPortal>
        <SelectContent
          ref="content"
          position="popper"
          :side-offset="4"
          :avoid-collisions="true"
          :collision-padding="8"
          fallback-axis-side-direction="start"
          class="z-[calc(var(--z-modal)+1)] w-[var(--reka-select-trigger-width)] min-w-32 max-w-[calc(100vw-1rem)] overflow-hidden rounded-control border border-line bg-paper-2 py-1 text-ink shadow-2 motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        >
          <SelectViewport class="max-h-[min(20rem,calc(var(--reka-select-content-available-height)_-_0.625rem))] overflow-auto">
            <template v-for="(g, gi) in groups" :key="g.name">
              <SelectSeparator v-if="gi > 0 && g.name" class="my-1 h-px bg-line" />
              <SelectGroup>
                <SelectLabel v-if="g.name" class="px-3 pb-1 pt-2 text-xs font-medium text-ink-2">{{ g.name }}</SelectLabel>
                <SelectItem
                  v-for="o in g.items"
                  :key="key(o.value)"
                  :value="key(o.value)"
                  :disabled="o.disabled"
                  :text-value="o.label"
                  class="relative mx-1 flex cursor-default select-none items-center gap-2 rounded-control px-2 text-sm tabular-nums text-ink outline-none data-[disabled]:cursor-not-allowed data-[highlighted]:bg-accent-soft data-[state=checked]:font-semibold data-[disabled]:text-ink-2 [@media(pointer:coarse)]:min-h-11"
                  :class="ITEM[sz]"
                >
                  <UiTooltip :text="o.disabled ? o.disabledReason : undefined" :disabled="!o.disabled || !o.disabledReason" side="right">
                    <span class="flex min-w-0 flex-1 items-center gap-2">
                      <slot name="option" :option="o" :selected="key(o.value) === current">
                        <SelectItemText class="min-w-0 flex-1 truncate">{{ o.label }}</SelectItemText>
                      </slot>
                      <span v-if="o.disabled && o.disabledReason" class="sr-only">{{ o.disabledReason }}</span>
                    </span>
                  </UiTooltip>
                  <SelectItemIndicator class="ms-auto shrink-0 text-accent-text"
                    ><span class="lucide-check size-4" aria-hidden="true"></span
                  ></SelectItemIndicator>
                </SelectItem>
              </SelectGroup>
            </template>
          </SelectViewport>
        </SelectContent>
      </SelectPortal>
    </SelectRoot>
    <p v-if="error" :id="inputId + '-err'" data-part="error" :data-testid="testid ? testid + '-error' : undefined" class="flex items-start gap-1.5 text-sm font-medium text-danger">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span><span><span class="sr-only">{{ __('Error:') }} </span>{{ error }}</span>
    </p>
    <p v-else-if="help" :id="inputId + '-help'" data-part="help" class="text-sm text-ink-2">{{ help }}</p>
  </div>
</template>
