<script setup lang="ts">
// UiNumberField: a whole-number field (event length, buffers, seats, notice) with its label, help and error line
// (through UiField), an optional unit ("min", "days") and Decrease / Increase buttons.
// Reka: https://reka-ui.com/docs/components/number-field
//   parts: NumberField (NumberFieldRoot, NumberFieldInput, NumberFieldDecrement, NumberFieldIncrement); the input
//   sits in Field's FieldControl (as-child), so UiField's label, help and error are tied to it like UiInput's.
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/spinbutton/
// Keyboard: Up and Down step by `step`; Page Up and Page Down by 10 steps; Home and End go to the minimum and
//   maximum; typing a number and Enter or leaving the field commits it. The two buttons are pointer helpers and are
//   not Tab stops (APG spinbutton).
//
//   <UiNumberField v-model="form.duration" :label="__('Duration')" suffix="min" :min="5" :max="1440" :step="5"
//     data-testid="f-duration-custom" />
//
// Value: a number or null (empty). The value is committed when the field is left or on Enter, never mid-typing.
// A typed value outside min and max is KEPT and shown with "Enter {0} or more." / "Enter {0} or less." (forms keep
// what the user typed, plan 40 section 8.4 rule 8); the buttons and arrow keys never step past the limits. Inside a
// UiForm the check runs when UiForm says (on submit, then when the field is left); on its own the field checks
// itself once it has been left. `error` (set by the screen) always wins.
// Props as UiInput: modelValue, label, help, error, size (sm 32, md 36, lg 40, touch 44 px with 16 px text; any
// coarse pointer gets 44 px), suffix, id, hideLabel, name, required, optional, requiredMessage. Own: min, max,
// step (1), buttons (true), formatOptions (default: no grouping), disabled, readonly. Every other attribute
// (data-testid, aria-*, placeholder, class, listeners) lands on the input.
import { computed, defineComponent, inject, ref } from 'vue'
import { FieldControl, NumberFieldDecrement, NumberFieldIncrement, NumberFieldInput, NumberFieldRoot } from 'reka-ui'
import { __ } from '@/i18n'
import UiField, { UI_FIELD_KEY } from './UiField.vue'
import { UI_FORM_KEY } from './UiForm.vue'
import type { UiSize } from './types'

defineOptions({ name: 'UiNumberField', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue?: number | null
    label?: string
    help?: string
    error?: string
    size?: UiSize
    suffix?: string
    id?: string
    hideLabel?: boolean
    name?: string
    required?: boolean
    optional?: boolean
    requiredMessage?: string
    min?: number
    max?: number
    step?: number
    /** Show the Decrease and Increase buttons. */
    buttons?: boolean
    formatOptions?: Intl.NumberFormatOptions
    disabled?: boolean
    readonly?: boolean
  }>(),
  { modelValue: null, size: 'md', step: 1, buttons: true, formatOptions: () => ({ useGrouping: false }) },
)
const emit = defineEmits<{ 'update:modelValue': [number | null] }>()

const inField = inject(UI_FIELD_KEY, null)?.claim() ?? false
const inForm = !!inject(UI_FORM_KEY, null)
const Bare = defineComponent({ name: 'UiNumberFieldBare', setup: (_, { slots }) => () => slots.default?.() })

/** The message for a value, or '' when it is fine. Also given to UiForm through UiField's `validate`. */
function check(v: number | null | undefined): string {
  if (v === null || v === undefined || Number.isNaN(v)) return props.required ? props.requiredMessage || __('Fill in this field.') : ''
  if (props.min !== undefined && v < props.min) return __('Enter {0} or more.', [props.min])
  if (props.max !== undefined && v > props.max) return __('Enter {0} or less.', [props.max])
  return ''
}
const validate = (v: unknown) => {
  const n = v === '' || v === null || v === undefined ? null : Number(String(v).replace(/[^\d.-]/g, ''))
  return check(n) || null
}

// On its own (no UiForm), the field shows its own message once it has been left.
const left = ref(false)
const ownError = computed(() => (inForm || !left.value ? '' : check(props.modelValue)))
const shownError = computed(() => props.error || ownError.value || undefined)

function onUpdate(v: number | undefined) {
  emit('update:modelValue', v === undefined || Number.isNaN(v) ? null : v)
}

const HEIGHT: Record<UiSize, string> = {
  sm: 'min-h-8 text-sm',
  md: 'min-h-9 text-sm',
  lg: 'min-h-10 text-sm',
  touch: 'min-h-11 text-md',
}
const STEP_W: Record<UiSize, string> = { sm: 'w-8', md: 'w-9', lg: 'w-10', touch: 'w-11' }
</script>

<template>
  <component
    :is="inField ? Bare : UiField"
    v-bind="
      inField
        ? {}
        : {
            label,
            help,
            error: shownError,
            name,
            required,
            optional,
            hideLabel,
            disabled,
            validate,
            requiredMessage,
            testid: ($attrs['data-testid'] as string | undefined),
          }
    "
  >
    <NumberFieldRoot
      :model-value="modelValue ?? undefined"
      :min="min"
      :max="max"
      :step="step"
      :format-options="formatOptions"
      :disabled="disabled"
      :readonly="readonly"
      :required="required"
      allow-invalid
      class="flex min-w-0 items-stretch rounded-control border border-edge bg-paper-2 transition-colors duration-micro focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-focus data-[disabled]:bg-sunk"
      :class="shownError ? 'border-danger' : ''"
      :data-size="size"
      @update:model-value="onUpdate"
    >
      <NumberFieldDecrement
        v-if="buttons"
        class="inline-flex shrink-0 items-center justify-center rounded-s-control border-e border-edge text-ink-2 transition-colors duration-micro hover:bg-sunk hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 [@media(pointer:coarse)]:w-11"
        :class="STEP_W[size] || STEP_W.md"
        data-part="decrement"
      >
        <span class="lucide-minus size-4" aria-hidden="true"></span>
      </NumberFieldDecrement>
      <FieldControl as-child :id="id" v-bind="$attrs" @blur="left = true">
        <NumberFieldInput
          class="block w-full min-w-0 bg-transparent px-3 py-1.5 tabular-nums text-ink outline-none placeholder:text-ink-2 disabled:cursor-not-allowed disabled:text-ink-2 [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:text-md"
          :class="[HEIGHT[size] || HEIGHT.md, buttons ? 'text-center' : '']"
        />
      </FieldControl>
      <span
        v-if="suffix"
        class="inline-flex shrink-0 items-center bg-sunk px-3 text-sm text-ink-2"
        :class="buttons ? 'border-s border-edge' : 'rounded-e-control border-s border-edge'"
        >{{ suffix }}</span
      >
      <NumberFieldIncrement
        v-if="buttons"
        class="inline-flex shrink-0 items-center justify-center rounded-e-control border-s border-edge text-ink-2 transition-colors duration-micro hover:bg-sunk hover:text-ink disabled:cursor-not-allowed disabled:opacity-60 [@media(pointer:coarse)]:w-11"
        :class="STEP_W[size] || STEP_W.md"
        data-part="increment"
      >
        <span class="lucide-plus size-4" aria-hidden="true"></span>
      </NumberFieldIncrement>
    </NumberFieldRoot>
  </component>
</template>
