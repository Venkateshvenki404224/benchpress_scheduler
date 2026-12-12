<script setup lang="ts">
// UiSwitch: an on/off setting that takes effect as a value of the form (Active, Allow guests to cancel).
// Reka: https://reka-ui.com/docs/components/switch
//   parts: Switch (SwitchRoot, SwitchThumb)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/switch/
// Keyboard: Space or Enter toggles; a click on the label toggles too.
//
//   <UiSwitch v-model="form.is_active" :label="__('Active')" :help="__('Off hides the booking page.')" data-testid="f-active" />
//
// Props kept: modelValue, label (or the default slot), help, disabled, error, id. No visible label: pass aria-label.
// State is not told by colour alone: the thumb moves to the end and shows a check when on. The track is 44 x 24 px;
// under a coarse pointer the switch is a 44 x 44 px target. Attributes (data-testid, aria-*) land on the switch; the
// error line gets "<data-testid>-error".
import { computed, useAttrs, useId } from 'vue'
import { SwitchRoot, SwitchThumb } from 'reka-ui'

defineOptions({ name: 'UiSwitch', inheritAttrs: false })
const props = defineProps<{ modelValue?: boolean; label?: string; help?: string; disabled?: boolean; error?: string; id?: string }>()
defineEmits<{ 'update:modelValue': [boolean] }>()
const attrs = useAttrs()
const testid = computed(() => attrs['data-testid'] as string | undefined)
const auto = useId()
const inputId = computed(() => props.id || 'ui-sw-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1" :data-invalid="error ? '' : undefined">
    <div class="flex min-h-9 items-center gap-3 [@media(pointer:coarse)]:min-h-11">
      <SwitchRoot
        :id="inputId"
        v-bind="$attrs"
        :model-value="!!modelValue"
        :disabled="disabled"
        class="group inline-flex h-6 w-11 shrink-0 cursor-pointer items-center justify-center rounded-full data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60 [@media(pointer:coarse)]:h-11 [@media(pointer:coarse)]:w-12"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        @update:model-value="(v: boolean) => $emit('update:modelValue', v)"
      >
        <span
          class="flex h-6 w-11 items-center rounded-full border p-0.5 transition-colors duration-micro group-data-[state=checked]:border-accent group-data-[state=checked]:bg-accent"
          :class="error ? 'border-danger bg-danger-soft' : 'border-edge bg-sunk'"
          aria-hidden="true"
        >
          <SwitchThumb
            class="pointer-events-none flex size-5 items-center justify-center rounded-full bg-ink-2 text-accent-text duration-micro motion-safe:transition-transform data-[state=checked]:translate-x-[1.125rem] data-[state=checked]:bg-accent-ink rtl:data-[state=checked]:-translate-x-[1.125rem]"
          >
            <span v-if="modelValue" class="lucide-check size-3" aria-hidden="true"></span>
          </SwitchThumb>
        </span>
      </SwitchRoot>
      <label
        v-if="label || $slots.default"
        :for="inputId"
        class="flex min-h-9 flex-1 cursor-pointer items-center text-sm font-medium [@media(pointer:coarse)]:min-h-11"
        :class="disabled ? 'cursor-not-allowed text-ink-2' : 'text-ink'"
      >
        <slot>{{ label }}</slot>
      </label>
    </div>
    <p v-if="error" :id="inputId + '-err'" data-part="error" :data-testid="testid ? testid + '-error' : undefined" class="flex items-start gap-1.5 text-sm font-medium text-danger">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span><span><span class="sr-only">{{ __('Error:') }} </span>{{ error }}</span>
    </p>
    <p v-else-if="help" :id="inputId + '-help'" data-part="help" class="text-sm text-ink-2">{{ help }}</p>
  </div>
</template>
