<script setup lang="ts">
// UiInput: a single-line text field with its label, help and error line (through UiField), an optional left icon
// and a right unit ("min", "days"). Inside a UiField it renders the control only and the field owns the words.
// Reka: https://reka-ui.com/docs/components/field
//   parts: Field (FieldControl as-child on the native <input>; FieldRoot, FieldLabel, FieldDescription, FieldError
//   through UiField)
// APG: none (native textbox; https://www.w3.org/WAI/tutorials/forms/labels/)
// Keyboard: Native text editing; Enter submits the enclosing form.
//
//   <UiInput v-model="title" :label="__('Title')" name="title" required maxlength="140" data-testid="f-title" />
//   <UiInput v-model="notice" :label="__('Minimum notice')" suffix="min" inputmode="numeric" :error="errors.notice" />
//
// Props kept from the old wrapper: modelValue, label, help, error, size (sm 32 px, md 36 px, lg 40 px, and touch:
// 44 px with 16 px text, for guest pages; any coarse pointer also gets 44 px and 16 px), icon (a class), suffix, id,
// type, hideLabel. New: name, required, optional, validate, requiredMessage (passed to UiField).
// Every other attribute (data-testid, autocomplete, maxlength, inputmode, placeholder, autocapitalize, aria-*,
// listeners, class) lands on the <input>. update:modelValue sends the text as typed (a string).
import { defineComponent, inject } from 'vue'
import { FieldControl } from 'reka-ui'
import type { FieldValidateFn } from 'reka-ui'
import UiField, { UI_FIELD_KEY } from './UiField.vue'
import type { UiSize } from './types'

defineOptions({ name: 'UiInput', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue?: string | number | null
    label?: string
    help?: string
    error?: string
    size?: UiSize
    icon?: string
    suffix?: string
    id?: string
    type?: string
    hideLabel?: boolean
    name?: string
    required?: boolean
    optional?: boolean
    validate?: FieldValidateFn
    requiredMessage?: string
  }>(),
  { size: 'md', type: 'text' },
)
const emit = defineEmits<{ 'update:modelValue': [string] }>()

// Inside a UiField (the first control claims it) the field is already there.
const inField = inject(UI_FIELD_KEY, null)?.claim() ?? false
const Bare = defineComponent({ name: 'UiInputBare', setup: (_, { slots }) => () => slots.default?.() })

const HEIGHT: Record<UiSize, string> = {
  sm: 'min-h-8 text-sm',
  md: 'min-h-9 text-sm',
  lg: 'min-h-10 text-sm',
  touch: 'min-h-11 text-md',
}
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
            error,
            name,
            required,
            optional,
            hideLabel,
            validate,
            requiredMessage,
            testid: ($attrs['data-testid'] as string | undefined),
          }
    "
  >
    <div class="relative flex min-w-0 items-stretch">
      <span
        v-if="icon"
        class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-ink-2"
        :class="icon"
        aria-hidden="true"
      ></span>
      <FieldControl
        as-child
        :id="id"
        :model-value="modelValue === null ? '' : modelValue"
        v-bind="$attrs"
        @update:model-value="emit('update:modelValue', String($event))"
      >
        <input
          :type="type"
          :data-size="size"
          class="block w-full min-w-0 rounded-control border border-edge bg-paper-2 px-3 py-1.5 text-ink transition-colors duration-micro placeholder:text-ink-2 disabled:cursor-not-allowed disabled:bg-sunk disabled:text-ink-2 read-only:bg-sunk active:border-ink-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus data-[invalid]:border-danger [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:text-md"
          :class="[HEIGHT[size] || HEIGHT.md, icon ? 'ps-10' : '', suffix ? 'rounded-e-none' : '']"
        />
      </FieldControl>
      <span
        v-if="suffix"
        class="inline-flex shrink-0 items-center rounded-e-control border border-s-0 border-edge bg-sunk px-3 text-sm text-ink-2"
        >{{ suffix }}</span
      >
    </div>
  </component>
</template>
