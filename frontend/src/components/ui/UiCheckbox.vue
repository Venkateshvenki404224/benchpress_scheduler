<script setup lang="ts">
// UiCheckbox: one yes/no answer with its label (consent, "Send a reminder"), or the mixed state of a group.
// Reka: https://reka-ui.com/docs/components/checkbox
//   parts: Checkbox (CheckboxRoot, CheckboxIndicator)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/
// Keyboard: Space toggles (Enter does not, as the pattern says); a click on the label toggles too. A link inside the
//   label slot is its own Tab stop and does not toggle the box.
//
//   <UiCheckbox v-model="form.consent" :label="__('I agree to the privacy notice')" required :error="errors.consent" data-testid="bf-consent" />
//
// Props kept: modelValue (true, false or 'indeterminate'), label (or the default slot), help, disabled, error, id,
//   required (adds hidden "(required)" to the label). The box is 20 px inside a 24 px target; under a coarse pointer
//   the target is 44 x 44 px. Checked shows a check, mixed a dash, so the state is not colour alone. Attributes
//   (data-testid, aria-*) land on the checkbox; the error line gets "<data-testid>-error" (ux spec 44 section 5.5).
import { computed, useAttrs, useId } from 'vue'
import { CheckboxIndicator, CheckboxRoot } from 'reka-ui'

defineOptions({ name: 'UiCheckbox', inheritAttrs: false })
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
const attrs = useAttrs()
const testid = computed(() => attrs['data-testid'] as string | undefined)
const auto = useId()
const inputId = computed(() => props.id || 'ui-cbx-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1" :data-invalid="error ? '' : undefined">
    <div class="flex items-start gap-2">
      <CheckboxRoot
        :id="inputId"
        v-bind="$attrs"
        :model-value="modelValue ?? false"
        :disabled="disabled"
        :required="required"
        class="group inline-flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-control data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60 [@media(pointer:coarse)]:-my-2.5 [@media(pointer:coarse)]:size-11 [@media(pointer:coarse)]:-ms-2.5"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        @update:model-value="(v: boolean | 'indeterminate') => $emit('update:modelValue', v)"
      >
        <span
          class="flex size-5 items-center justify-center rounded-control border bg-paper-2 text-accent-ink transition-colors duration-micro group-data-[state=checked]:border-accent group-data-[state=indeterminate]:border-accent group-data-[state=checked]:bg-accent group-data-[state=indeterminate]:bg-accent"
          :class="error ? 'border-danger' : 'border-edge'"
          aria-hidden="true"
        >
          <CheckboxIndicator class="flex items-center justify-center">
            <span v-if="modelValue === 'indeterminate'" class="lucide-minus size-3.5" aria-hidden="true"></span>
            <span v-else class="lucide-check size-3.5" aria-hidden="true"></span>
          </CheckboxIndicator>
        </span>
      </CheckboxRoot>
      <label
        v-if="label || $slots.default"
        :for="inputId"
        class="min-w-0 flex-1 cursor-pointer py-0.5 text-sm font-medium leading-5"
        :class="disabled ? 'cursor-not-allowed text-ink-2' : 'text-ink'"
      >
        <slot>{{ label }}</slot><span v-if="required" class="sr-only"> ({{ __('required') }})</span>
      </label>
    </div>
    <p v-if="error" :id="inputId + '-err'" data-part="error" :data-testid="testid ? testid + '-error' : undefined" class="flex items-start gap-1.5 ps-8 text-sm font-medium text-danger">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span><span><span class="sr-only">{{ __('Error:') }} </span>{{ error }}</span>
    </p>
    <p v-else-if="help" :id="inputId + '-help'" data-part="help" class="ps-8 text-sm text-ink-2">{{ help }}</p>
  </div>
</template>
