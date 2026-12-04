<script setup lang="ts">
// Select on reka-ui's Select parts (design notes §6.4). No native <select>. Type-ahead and arrow keys come from Reka.
// Reka needs non-empty string values, so numbers and null are mapped here and mapped back on emit.
//   <UiSelect v-model="minutes" :options="times" label="From" size="touch" />
// A disabled option may carry `disabledReason`: shown as a tooltip and as sr-only text.
// Attributes (data-testid, aria-*) land on the trigger.
import { computed, useId } from 'vue'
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
import UiTooltip from './UiTooltip.vue'

type Value = string | number | null
export interface UiSelectOption {
  label: string
  value: Value
  disabled?: boolean
  disabledReason?: string
  group?: string
}

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: Value
    options: UiSelectOption[]
    label?: string
    placeholder?: string
    size?: 'sm' | 'md' | 'lg' | 'touch'
    disabled?: boolean
    error?: string
    help?: string
    id?: string
    name?: string
  }>(),
  { modelValue: null, size: 'md' },
)
const emit = defineEmits<{ 'update:modelValue': [Value] }>()

const auto = useId()
const inputId = computed(() => props.id || 'ui-sel-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)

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
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <label v-if="label" :for="inputId" class="form-label">{{ label }}</label>
    <SelectRoot :model-value="hasCurrent ? current : undefined" :disabled="disabled" :name="name" @update:model-value="onPick">
      <SelectTrigger
        :id="inputId"
        v-bind="$attrs"
        class="form-input flex w-full items-center justify-between gap-2 text-left font-semibold data-[placeholder]:font-normal data-[placeholder]:text-ink-faint disabled:cursor-not-allowed disabled:bg-subtle disabled:text-ink-disabled"
        :class="[
          size === 'touch' ? 'min-h-11 h-12' : size === 'lg' ? 'h-12 min-h-11' : size === 'sm' ? 'h-9 max-lg:min-h-11' : 'h-10 max-lg:min-h-11',
          error ? 'border-danger-solid bg-danger-bg/60 text-danger' : '',
        ]"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        :aria-label="label ? undefined : ($attrs['aria-label'] as string | undefined)"
      >
        <span class="flex min-w-0 items-center gap-2">
          <slot name="trigger-prefix" />
          <SelectValue :placeholder="placeholder ?? __('Choose')" class="truncate">{{ selectedLabel }}</SelectValue>
        </span>
        <SelectIcon class="shrink-0 text-ink-muted"><span class="lucide-chevron-down size-4" aria-hidden="true"></span></SelectIcon>
      </SelectTrigger>
      <SelectPortal>
        <SelectContent
          position="popper"
          :side-offset="4"
          :collision-padding="8"
          class="z-[58] w-[var(--reka-select-trigger-width)] min-w-[8rem] max-w-[calc(100vw-1rem)] overflow-hidden rounded-md border border-line bg-surface py-2 text-ink shadow-bc-raised motion-safe:animate-bc-in dark:bg-[#1b2e4b]"
        >
          <SelectViewport class="max-h-[min(320px,var(--reka-select-content-available-height))] overflow-auto">
            <template v-for="(g, gi) in groups" :key="g.name">
              <SelectSeparator v-if="gi > 0 && g.name" class="my-1 h-px bg-line" />
              <SelectGroup>
                <SelectLabel v-if="g.name" class="dropdown-label">{{ g.name }}</SelectLabel>
                <SelectItem
                  v-for="o in g.items"
                  :key="key(o.value)"
                  :value="key(o.value)"
                  :disabled="o.disabled"
                  :text-value="o.label"
                  class="dropdown-item min-h-11 data-[highlighted]:bg-primary/10 data-[highlighted]:text-primary data-[disabled]:cursor-not-allowed data-[disabled]:text-ink-disabled lg:min-h-9"
                  :class="size === 'touch' ? 'lg:min-h-11' : ''"
                >
                  <UiTooltip :text="o.disabled ? o.disabledReason : undefined" :disabled="!o.disabled || !o.disabledReason" side="right">
                    <span class="flex min-w-0 flex-1 items-center gap-2" :tabindex="o.disabled && o.disabledReason ? 0 : undefined">
                      <slot name="option" :option="o" :selected="key(o.value) === current">
                        <SelectItemText class="min-w-0 flex-1 truncate">{{ o.label }}</SelectItemText>
                      </slot>
                      <span v-if="o.disabled && o.disabledReason" class="sr-only">{{ o.disabledReason }}</span>
                    </span>
                  </UiTooltip>
                  <SelectItemIndicator class="shrink-0 text-primary"
                    ><span class="lucide-check size-4" aria-hidden="true"></span
                  ></SelectItemIndicator>
                </SelectItem>
              </SelectGroup>
            </template>
          </SelectViewport>
        </SelectContent>
      </SelectPortal>
    </SelectRoot>
    <p v-if="error" :id="inputId + '-err'" class="form-error flex items-center gap-1">
      <span class="lucide-circle-alert size-3.5 shrink-0" aria-hidden="true"></span>{{ error }}
    </p>
    <p v-else-if="help" :id="inputId + '-help'" class="form-help">{{ help }}</p>
  </div>
</template>
