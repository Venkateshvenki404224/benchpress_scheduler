<script setup lang="ts">
// UiRadioGroup: pick one of a few visible choices. Variants: `list` (a dot and a label per row), `cards` (a bordered
// card per choice, with an icon and help) and `swatches` (round colour chips; prefer UiColorField for colours).
// Reka: https://reka-ui.com/docs/components/radio-group
//   parts: RadioGroup (RadioGroupRoot, RadioGroupItem, RadioGroupIndicator)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/radio/
// Keyboard: Tab enters the group on the checked choice (or the first); arrows move and check, wrapping at the ends;
//   Space checks the focused choice; Tab leaves the group. Disabled choices are skipped.
//
//   <UiRadioGroup v-model="form.kind" :options="kinds" variant="cards" orientation="horizontal" :label="__('Kind')" data-testid="f-kind" />
//
// Props kept: modelValue, options ({value, label, help, disabled, disabledReason, icon}), label (names the group),
//   ariaLabel (when there is no visible label), variant, orientation, disabled, error, help, name. A disabled choice
//   with `disabledReason` shows it as a tooltip on hover and as hidden text read with the choice. Slot `option`
//   ({option, checked}) replaces a choice's words. A checked choice shows a filled dot or a check, not colour alone.
// `orientation` sets the layout only and is not passed to Reka: APG radio moves on both arrow axes (Down/Right next,
//   Up/Left previous), and Reka's roving focus would ignore the off-axis pair (T-38 apg-radio).
// Targets: the list dot is 24 px (44 px under a coarse pointer), a card at least 56 px tall, a swatch 44 px.
// Attributes (data-testid, class) land on the root; the error line gets "<data-testid>-error". An option's own
//   `testid` lands on its radio (the role="radio" button), like UiToggleGroup's per-item testid.
import { computed, useAttrs, useId } from 'vue'
import { RadioGroupIndicator, RadioGroupItem, RadioGroupRoot } from 'reka-ui'
import { ON_FILL, SURFACES, contrast } from '@/design/brand.js'
import UiTooltip from './UiTooltip.vue'

export interface UiRadioOption {
  value: string
  label: string
  help?: string
  disabled?: boolean
  disabledReason?: string
  icon?: string
  testid?: string
}

defineOptions({ name: 'UiRadioGroup' })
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
  { variant: 'list', orientation: 'vertical', modelValue: null, label: undefined, error: undefined, help: undefined, name: undefined, ariaLabel: undefined },
)
defineEmits<{ 'update:modelValue': [string] }>()
const attrs = useAttrs()
const testid = computed(() => attrs['data-testid'] as string | undefined)
const uid = useId()
const legendId = 'ui-rg-' + uid + '-legend'
const errId = 'ui-rg-' + uid + '-err'
const helpId = 'ui-rg-' + uid + '-help'
const describedBy = computed(() => (props.error ? errId : props.help ? helpId : undefined))
const optId = (i: number) => 'ui-rg-' + uid + '-' + i

/** The check on a swatch: the on-fill near-white or the light ink, whichever reads better on that colour. */
function readableOn(hex: string) {
  if (!/^#?[0-9a-f]{6}$/i.test(hex)) return ON_FILL
  const ink = SURFACES.light.ink
  return contrast(ON_FILL, hex) >= contrast(ink, hex) ? ON_FILL : ink
}
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1.5" :data-invalid="error ? '' : undefined">
    <div v-if="label" :id="legendId" class="text-sm font-medium text-ink">{{ label }}</div>
    <RadioGroupRoot
      :model-value="modelValue ?? undefined"
      :name="name"
      :disabled="disabled"
      :aria-labelledby="label ? legendId : undefined"
      :aria-label="label ? undefined : ariaLabel"
      :aria-invalid="error ? 'true' : undefined"
      :aria-describedby="describedBy"
      class="flex"
      :class="[
        orientation === 'horizontal' || variant === 'swatches' ? 'flex-row flex-wrap' : 'flex-col',
        variant === 'cards' ? 'gap-2' : variant === 'swatches' ? 'gap-1' : orientation === 'horizontal' ? 'gap-x-6 gap-y-1' : 'gap-1',
      ]"
      @update:model-value="(v) => $emit('update:modelValue', String(v))"
    >
      <template v-for="(o, i) in options" :key="o.value">
        <UiTooltip :text="o.disabledReason" :disabled="!o.disabled || !o.disabledReason" side="top">
          <!-- list -->
          <div v-if="variant === 'list'" class="flex items-start gap-2 py-1">
            <RadioGroupItem
              :id="optId(i)"
              :value="o.value"
            :data-testid="o.testid"
              :disabled="o.disabled"
              class="group inline-flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-full data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60 [@media(pointer:coarse)]:-my-2.5 [@media(pointer:coarse)]:size-11 [@media(pointer:coarse)]:-ms-2.5"
            >
              <span
                class="flex size-5 items-center justify-center rounded-full border bg-paper-2 transition-colors duration-micro group-data-[state=checked]:border-accent"
                :class="error ? 'border-danger' : 'border-edge'"
                aria-hidden="true"
              >
                <RadioGroupIndicator class="block size-2.5 rounded-full bg-accent" />
              </span>
            </RadioGroupItem>
            <label :for="optId(i)" class="min-w-0 flex-1 cursor-pointer py-0.5 text-sm leading-5" :class="o.disabled ? 'cursor-not-allowed text-ink-2' : 'text-ink'">
              <slot name="option" :option="o" :checked="modelValue === o.value"
                ><span class="font-medium">{{ o.label }}</span
                ><span v-if="o.help" class="mt-0.5 block text-ink-2">{{ o.help }}</span></slot
              >
              <span v-if="o.disabled && o.disabledReason" class="sr-only"> {{ o.disabledReason }}</span>
            </label>
          </div>
          <!-- cards. The card sits in a span so the tooltip of a disabled card shows on hover (a disabled button gets none). -->
          <span v-else-if="variant === 'cards'" class="flex min-w-0 flex-1" :class="orientation === 'horizontal' ? 'basis-40' : ''">
            <RadioGroupItem
              :id="optId(i)"
              :value="o.value"
              :data-testid="o.testid"
              :disabled="o.disabled"
              class="relative flex min-h-14 w-full flex-1 cursor-pointer items-start gap-3 rounded-control border bg-paper-2 p-3 text-start text-ink transition-colors duration-micro hover:bg-sunk data-[disabled]:cursor-not-allowed data-[state=checked]:border-accent data-[state=checked]:bg-accent-soft data-[disabled]:text-ink-2 data-[disabled]:opacity-60"
              :class="error ? 'border-danger' : 'border-edge'"
            >
              <span v-if="o.icon" :class="[o.icon, 'mt-0.5 size-5 shrink-0 text-ink-2']" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 pe-6">
                <slot name="option" :option="o" :checked="modelValue === o.value"
                  ><span class="block text-sm font-medium">{{ o.label }}</span
                  ><span v-if="o.help" class="mt-0.5 block text-sm text-ink-2">{{ o.help }}</span></slot
                >
                <span v-if="o.disabled && o.disabledReason" class="sr-only"> {{ o.disabledReason }}</span>
              </span>
              <RadioGroupIndicator class="absolute end-3 top-3 text-accent-strong"
                ><span class="lucide-check size-4" aria-hidden="true"></span
              ></RadioGroupIndicator>
            </RadioGroupItem>
          </span>
          <!-- swatches -->
          <RadioGroupItem
            v-else
            :id="optId(i)"
            :value="o.value"
            :data-testid="o.testid"
            :disabled="o.disabled"
            :aria-label="o.label || o.value"
            class="group flex size-11 cursor-pointer items-center justify-center rounded-full data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60"
          >
            <span
              class="flex size-8 items-center justify-center rounded-full border border-line ring-offset-2 ring-offset-paper group-data-[state=checked]:ring-2 group-data-[state=checked]:ring-ink"
              :style="{ backgroundColor: o.value, color: readableOn(o.value) }"
            >
              <RadioGroupIndicator><span class="lucide-check size-4" aria-hidden="true"></span></RadioGroupIndicator>
            </span>
          </RadioGroupItem>
        </UiTooltip>
      </template>
    </RadioGroupRoot>
    <p v-if="error" :id="errId" data-part="error" :data-testid="testid ? testid + '-error' : undefined" class="flex items-start gap-1.5 text-sm font-medium text-danger">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span><span><span class="sr-only">{{ __('Error:') }} </span>{{ error }}</span>
    </p>
    <p v-else-if="help" :id="helpId" data-part="help" class="text-sm text-ink-2">{{ help }}</p>
  </div>
</template>
