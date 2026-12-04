<script setup lang="ts">
// Radio group on reka-ui's RadioGroup parts (design notes §6.8). Variants: list, cards, swatches.
// Arrow keys move and select (Reka roving focus). A disabled option with `disabledReason` shows a tooltip and
// sr-only text. Swatch `value` must be a colour such as #4361EE; its aria-label is `label` or the value.
import { computed, useId } from 'vue'
import { RadioGroupIndicator, RadioGroupItem, RadioGroupRoot } from 'reka-ui'
import UiTooltip from './UiTooltip.vue'

export interface UiRadioOption {
  value: string
  label: string
  help?: string
  disabled?: boolean
  disabledReason?: string
  icon?: string
}
const props = withDefaults(
  defineProps<{
    modelValue?: string | null
    options: UiRadioOption[]
    label?: string
    variant?: 'list' | 'cards' | 'swatches'
    orientation?: 'vertical' | 'horizontal'
    disabled?: boolean
    error?: string
    help?: string
    name?: string
    ariaLabel?: string
  }>(),
  { variant: 'list', orientation: 'vertical', modelValue: null },
)
defineEmits<{ 'update:modelValue': [string] }>()
const uid = useId()
const legendId = 'ui-rg-' + uid + '-legend'
const errId = 'ui-rg-' + uid + '-err'
const helpId = 'ui-rg-' + uid + '-help'
const describedBy = computed(() => (props.error ? errId : props.help ? helpId : undefined))
const optId = (i: number) => 'ui-rg-' + uid + '-' + i

function readableOn(hex: string) {
  // White or near-black, whichever has the higher WCAG contrast on the swatch (T-42: the old 0.4 cut-off gave white on green, 3.0:1).
  const m = /^#?([0-9a-f]{6})$/i.exec(hex)
  if (!m) return '#ffffff'
  const n = parseInt(m[1], 16)
  const lin = (c: number) => ((c /= 255) <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4))
  const L = 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255)
  const onWhite = 1.05 / (L + 0.05)
  const onDark = (L + 0.05) / (0.0085 + 0.05) // #0E1726 has relative luminance about 0.0085
  return onWhite >= onDark ? '#ffffff' : '#0E1726'
}
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <div v-if="label" :id="legendId" class="form-label">{{ label }}</div>
    <RadioGroupRoot
      :model-value="modelValue ?? undefined"
      :name="name"
      :disabled="disabled"
      :orientation="orientation"
      :aria-labelledby="label ? legendId : undefined"
      :aria-label="label ? undefined : ariaLabel"
      :aria-invalid="error ? 'true' : undefined"
      :aria-describedby="describedBy"
      class="flex"
      :class="[
        orientation === 'horizontal' || variant === 'swatches' ? 'flex-row flex-wrap' : 'flex-col',
        variant === 'cards' ? 'gap-2' : variant === 'swatches' ? 'gap-1' : 'gap-0',
      ]"
      @update:model-value="(v) => $emit('update:modelValue', String(v))"
    >
      <template v-for="(o, i) in options" :key="o.value">
        <UiTooltip :text="o.disabledReason" :disabled="!o.disabled || !o.disabledReason" side="top">
          <!-- list -->
          <div v-if="variant === 'list'" class="flex min-h-11 items-start gap-3 py-[11px]" :tabindex="o.disabled && o.disabledReason ? 0 : undefined">
            <RadioGroupItem
              :id="optId(i)"
              :value="o.value"
              :disabled="o.disabled"
              class="mt-px flex size-5 shrink-0 cursor-pointer items-center justify-center rounded-full border-2 border-line-strong bg-surface transition-colors data-[state=checked]:border-primary data-[disabled]:cursor-not-allowed data-[disabled]:border-line data-[disabled]:bg-subtle"
              :class="error ? 'border-danger-solid' : ''"
            >
              <RadioGroupIndicator class="block size-2.5 rounded-full bg-primary" />
            </RadioGroupItem>
            <label :for="optId(i)" class="flex-1 cursor-pointer text-sm leading-5" :class="o.disabled ? 'cursor-not-allowed text-ink-disabled' : 'text-ink'">
              <slot name="option" :option="o" :checked="modelValue === o.value"
                ><span class="font-semibold">{{ o.label }}</span
                ><span v-if="o.help" class="form-help mt-0 block">{{ o.help }}</span></slot
              >
              <span v-if="o.disabled && o.disabledReason" class="sr-only"> {{ o.disabledReason }}</span>
            </label>
          </div>
          <!-- cards. A disabled card sits in a focusable span so the tooltip shows on hover and focus (a disabled button gets neither). -->
          <span v-else-if="variant === 'cards'" class="flex min-w-0 flex-1" :class="orientation === 'horizontal' ? 'basis-[10rem]' : ''" :tabindex="o.disabled && o.disabledReason ? 0 : undefined">
          <RadioGroupItem
            :id="optId(i)"
            :value="o.value"
            :disabled="o.disabled"
            class="relative flex min-h-14 w-full flex-1 cursor-pointer items-start gap-3 rounded-md border border-line bg-surface p-3 text-left transition-colors hover:border-line-strong data-[state=checked]:border-primary data-[state=checked]:bg-primary-light data-[disabled]:pointer-events-none data-[disabled]:bg-subtle data-[disabled]:text-ink-disabled data-[disabled]:hover:border-line"
            :class="error ? 'border-danger-solid' : ''"
          >
            <span v-if="o.icon" :class="[o.icon, 'mt-0.5 size-5 shrink-0']" aria-hidden="true"></span>
            <span class="min-w-0 flex-1 pr-6">
              <slot name="option" :option="o" :checked="modelValue === o.value"
                ><span class="block text-sm font-semibold">{{ o.label }}</span
                ><span v-if="o.help" class="form-help mt-0.5 block">{{ o.help }}</span></slot
              >
              <span v-if="o.disabled && o.disabledReason" class="sr-only"> {{ o.disabledReason }}</span>
            </span>
            <RadioGroupIndicator class="absolute right-3 top-3 text-primary"
              ><span class="lucide-check size-4" aria-hidden="true"></span
            ></RadioGroupIndicator>
          </RadioGroupItem>
          </span>
          <!-- swatches -->
          <RadioGroupItem
            v-else
            :id="optId(i)"
            :value="o.value"
            :disabled="o.disabled"
            :aria-label="o.label || o.value"
            class="flex size-11 cursor-pointer items-center justify-center rounded-full data-[disabled]:cursor-not-allowed data-[disabled]:opacity-50"
          >
            <span
              class="flex size-9 items-center justify-center rounded-full border border-black/10 transition-shadow"
              :class="modelValue === o.value ? 'ring-2 ring-ink ring-offset-2 ring-offset-surface' : ''"
              :style="{ backgroundColor: o.value, color: readableOn(o.value) }"
            >
              <RadioGroupIndicator><span class="lucide-check size-4" aria-hidden="true"></span></RadioGroupIndicator>
            </span>
          </RadioGroupItem>
        </UiTooltip>
      </template>
    </RadioGroupRoot>
    <p v-if="error" :id="errId" class="form-error flex items-center gap-1">
      <span class="lucide-circle-alert size-3.5 shrink-0" aria-hidden="true"></span>{{ error }}
    </p>
    <p v-else-if="help" :id="helpId" class="form-help">{{ help }}</p>
  </div>
</template>
