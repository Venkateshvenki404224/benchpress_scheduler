<script setup lang="ts">
// Switch on reka-ui's Switch parts (design notes §6.6). The whole row is a 44 px target.
// State is not colour only: the on thumb shows a check. No visible label: pass aria-label.
import { computed, useId } from 'vue'
import { SwitchRoot, SwitchThumb } from 'reka-ui'

defineOptions({ inheritAttrs: false })
const props = defineProps<{ modelValue?: boolean; label?: string; help?: string; disabled?: boolean; error?: string; id?: string }>()
defineEmits<{ 'update:modelValue': [boolean] }>()
const auto = useId()
const inputId = computed(() => props.id || 'ui-sw-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <div class="flex min-h-11 items-center gap-3">
      <SwitchRoot
        :id="inputId"
        v-bind="$attrs"
        :model-value="!!modelValue"
        :disabled="disabled"
        class="relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full bg-line-strong transition-colors data-[state=checked]:bg-primary data-[disabled]:cursor-not-allowed data-[disabled]:bg-line"
        :class="error ? 'ring-2 ring-danger-solid' : ''"
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="describedBy"
        @update:model-value="(v: boolean) => $emit('update:modelValue', v)"
      >
        <SwitchThumb
          class="pointer-events-none flex size-5 translate-x-0.5 items-center justify-center rounded-full bg-white shadow transition-transform data-[state=checked]:translate-x-[22px] data-[disabled]:bg-ink-disabled/60"
        >
          <span v-if="modelValue" class="lucide-check size-3 text-primary" aria-hidden="true"></span>
        </SwitchThumb>
      </SwitchRoot>
      <label
        v-if="label || $slots.default"
        :for="inputId"
        class="flex min-h-11 flex-1 cursor-pointer items-center text-sm font-semibold"
        :class="disabled ? 'cursor-not-allowed text-ink-disabled' : 'text-ink'"
      >
        <slot>{{ label }}</slot>
      </label>
    </div>
    <p v-if="error" :id="inputId + '-err'" class="form-error flex items-center gap-1">
      <span class="lucide-circle-alert size-3.5 shrink-0" aria-hidden="true"></span>{{ error }}
    </p>
    <p v-else-if="help" :id="inputId + '-help'" class="form-help">{{ help }}</p>
  </div>
</template>
