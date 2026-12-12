<script setup lang="ts">
// UiTextarea: a multi-line text field with its label, help and error line (through UiField). Inside a UiField it
// renders the control only and the field owns the words.
// Reka: https://reka-ui.com/docs/components/field
//   parts: Field (FieldControl as-child on the native <textarea>; FieldRoot, FieldLabel, FieldDescription,
//   FieldError through UiField)
// APG: none (native multi-line textbox; https://www.w3.org/WAI/tutorials/forms/labels/)
// Keyboard: Native text editing; Enter adds a line (it never submits the form).
//
//   <UiTextarea v-model="notes" :label="__('Anything to share before the meeting?')" name="notes" optional
//     maxlength="1000" :rows="4" data-testid="bf-notes" />
//
// Props: modelValue, label, help, error, rows (default 4), size (md, or touch: 16 px text for guest pages; any coarse
// pointer also gets 16 px), id, hideLabel, name, required, optional, validate, requiredMessage. Every other
// attribute (data-testid, maxlength, placeholder, autocomplete, aria-*, listeners, class) lands on the <textarea>.
// It grows only when the user drags its corner (block direction only).
import { defineComponent, inject } from 'vue'
import { FieldControl } from 'reka-ui'
import type { FieldValidateFn } from 'reka-ui'
import UiField, { UI_FIELD_KEY } from './UiField.vue'

defineOptions({ name: 'UiTextarea', inheritAttrs: false })

withDefaults(
  defineProps<{
    modelValue?: string | number | null
    label?: string
    help?: string
    error?: string
    rows?: number | string
    size?: 'md' | 'touch'
    id?: string
    hideLabel?: boolean
    name?: string
    required?: boolean
    optional?: boolean
    validate?: FieldValidateFn
    requiredMessage?: string
  }>(),
  { rows: 4, size: 'md' },
)
const emit = defineEmits<{ 'update:modelValue': [string] }>()

const inField = inject(UI_FIELD_KEY, null)?.claim() ?? false
const Bare = defineComponent({ name: 'UiTextareaBare', setup: (_, { slots }) => () => slots.default?.() })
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
    <FieldControl
      as-child
      :id="id"
      :model-value="modelValue === null ? '' : modelValue"
      v-bind="$attrs"
      @update:model-value="emit('update:modelValue', String($event))"
    >
      <textarea
        :rows="rows"
        :data-size="size"
        class="block w-full min-w-0 resize-y rounded-control border border-edge bg-paper-2 px-3 py-2 text-ink transition-colors duration-micro placeholder:text-ink-2 disabled:cursor-not-allowed disabled:bg-sunk disabled:text-ink-2 read-only:bg-sunk active:border-ink-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus data-[invalid]:border-danger [@media(pointer:coarse)]:text-md"
        :class="size === 'touch' ? 'min-h-11 text-md' : 'min-h-9 text-sm'"
      ></textarea>
    </FieldControl>
  </component>
</template>
