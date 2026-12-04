<script setup lang="ts">
// Vristo input (form-label + form-input + form-help / form-error), with an optional left icon and a right unit
// addon ("°F", "/min"). For a bare field, `<input class="form-input">` is enough; use this when you want the
// label, hint, error and aria wiring done for you.
//   <UiInput v-model="pulse" label="Pulse" suffix="/min" inputmode="numeric" :error="errors.pulse" data-testid="vf-pulse" />
// Attributes (data-testid, inputmode, autocomplete, placeholder, aria-*) land on the <input>.
import { computed, useId } from 'vue'

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: string | number | null
    label?: string
    help?: string
    error?: string
    size?: 'sm' | 'md' | 'lg'
    icon?: string
    suffix?: string
    id?: string
    type?: string
    hideLabel?: boolean
  }>(),
  { size: 'md', type: 'text' },
)
const emit = defineEmits<{ 'update:modelValue': [string] }>()
const auto = useId()
const inputId = computed(() => props.id || 'ui-in-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <label v-if="label" :for="inputId" class="form-label" :class="hideLabel ? 'sr-only' : ''">{{ label }}</label>
    <div class="flex" :class="icon ? 'form-icon-wrap' : ''">
      <span v-if="icon" class="form-icon" :class="icon" aria-hidden="true"></span>
      <input
        :id="inputId"
        v-bind="$attrs"
        :type="type"
        :value="modelValue ?? ''"
        class="form-input"
        :class="[size === 'lg' ? 'form-input-lg' : size === 'sm' ? 'form-input-sm' : '', suffix ? 'rounded-r-none' : '']"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
      />
      <span
        v-if="suffix"
        class="inline-flex shrink-0 items-center rounded-r-md border border-l-0 border-line-strong/70 bg-subtle px-3 text-sm font-semibold text-ink-muted"
        >{{ suffix }}</span
      >
    </div>
    <p v-if="error" :id="inputId + '-err'" class="form-error">{{ error }}</p>
    <p v-else-if="help" :id="inputId + '-help'" class="form-help">{{ help }}</p>
  </div>
</template>
