<script setup lang="ts">
// PasswordField: a password field with Show / Hide and an optional Caps Lock hint, on the kit: UiField (label,
// help, error, aria-describedby and aria-invalid through Reka Field), UiInput and UiButton.
//   <PasswordField v-model="pw" name="pwd" :label="__('Password')" autocomplete="current-password"
//     :required-message="__('Enter your password.')" caps-hint data-testid="login-password" />
// Show / Hide is a toggle button (aria-pressed) that keeps focus in the field. select() selects the typed text
// (after a wrong password, so the person can type it again).
import { ref, useAttrs, useId } from 'vue'
import { UiButton, UiField, UiInput } from '@/components/ui'

/** A field check, as UiField takes it: a message, or nothing when the value passes. */
type Check = (value: unknown) => string | undefined

defineOptions({ inheritAttrs: false })
const props = defineProps<{
  modelValue: string
  label: string
  name: string
  autocomplete: string
  requiredMessage: string
  validate?: Check
  help?: string
  readonly?: boolean
  capsHint?: boolean
}>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()
const attrs = useAttrs()
const testid = (attrs['data-testid'] as string | undefined) || props.name
const id = 'pw-' + useId()
const shown = ref(false)
const caps = ref(false)

function input(): HTMLInputElement | null {
  return document.getElementById(id) as HTMLInputElement | null
}
function onKey(e: KeyboardEvent) {
  if (props.capsHint && typeof e.getModifierState === 'function') caps.value = e.getModifierState('CapsLock')
}
function toggle() {
  shown.value = !shown.value
  input()?.focus()
}
defineExpose({ select: () => input()?.select(), focus: () => input()?.focus() })
</script>

<template>
  <UiField :label="label" :name="name" required :required-message="requiredMessage" :validate="validate" :help="help" :testid="testid">
    <div class="relative">
      <UiInput
        :id="id"
        :model-value="modelValue"
        :type="shown ? 'text' : 'password'"
        :autocomplete="autocomplete"
        :readonly="readonly"
        size="touch"
        spellcheck="false"
        autocapitalize="none"
        class="auth-48 pe-20"
        :data-testid="testid"
        @update:model-value="emit('update:modelValue', $event)"
        @keyup="onKey"
        @keydown="onKey"
      />
      <UiButton
        variant="quiet"
        size="sm"
        class="absolute end-1 top-1/2 min-h-10 -translate-y-1/2"
        :label="shown ? __('Hide') : __('Show')"
        :aria-pressed="shown ? 'true' : 'false'"
        :aria-controls="id"
        :data-testid="testid + '-reveal'"
        @click="toggle"
      />
    </div>
    <p v-if="capsHint" class="text-sm text-warn" :class="caps ? '' : 'sr-only'" aria-live="polite" :data-testid="testid + '-caps'">
      {{ caps ? __('Caps Lock is on.') : '' }}
    </p>
  </UiField>
</template>
