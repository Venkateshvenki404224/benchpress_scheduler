<script setup lang="ts">
// Checkbox on reka-ui's Checkbox parts (design notes §6.7). The row is at least 44 px and the label toggles it.
// A link inside the label slot is its own focusable element and does not toggle the box.
import { computed, useId } from 'vue'
import { CheckboxIndicator, CheckboxRoot } from 'reka-ui'

defineOptions({ inheritAttrs: false })
const props = defineProps<{
  modelValue?: boolean | 'indeterminate'
  label?: string
  help?: string
  disabled?: boolean
  error?: string
  id?: string
  required?: boolean
}>()
defineEmits<{ 'update:modelValue': [boolean | 'indeterminate'] }>()
const auto = useId()
const inputId = computed(() => props.id || 'ui-cbx-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <div class="flex min-h-11 items-start gap-3 py-[11px]">
      <CheckboxRoot
        :id="inputId"
        v-bind="$attrs"
        :model-value="modelValue ?? false"
        :disabled="disabled"
        :required="required"
        class="mt-px flex size-5 shrink-0 cursor-pointer items-center justify-center rounded border-2 border-line-strong bg-surface text-primary-fg transition-colors data-[state=checked]:border-primary data-[state=checked]:bg-primary data-[state=indeterminate]:border-primary data-[state=indeterminate]:bg-primary data-[disabled]:cursor-not-allowed data-[disabled]:border-line data-[disabled]:bg-subtle"
        :class="error ? 'border-danger-solid' : ''"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        @update:model-value="(v: boolean | 'indeterminate') => $emit('update:modelValue', v)"
      >
        <CheckboxIndicator class="flex items-center justify-center">
          <span v-if="modelValue === 'indeterminate'" class="lucide-minus size-3.5" aria-hidden="true"></span>
          <span v-else class="lucide-check size-3.5" aria-hidden="true"></span>
        </CheckboxIndicator>
      </CheckboxRoot>
      <label
        v-if="label || $slots.default"
        :for="inputId"
        class="flex-1 cursor-pointer text-sm font-semibold leading-5"
        :class="disabled ? 'cursor-not-allowed text-ink-disabled' : 'text-ink'"
      >
        <slot>{{ label }}</slot><span v-if="required" class="sr-only"> ({{ __('required') }})</span>
      </label>
    </div>
    <p v-if="error" :id="inputId + '-err'" class="form-error -mt-2 flex items-center gap-1">
      <span class="lucide-circle-alert size-3.5 shrink-0" aria-hidden="true"></span>{{ error }}
    </p>
    <p v-else-if="help" :id="inputId + '-help'" class="form-help -mt-2">{{ help }}</p>
  </div>
</template>
