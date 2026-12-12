<script lang="ts">
// UiField: one labelled form field: label above, the control, an optional help line, and the error line under it.
// Reka wires the ids: the label's `for` points at the control, and the help and error lines join the control's
// aria-describedby (FieldControl merges them), so the message by the field is read with it.
// Reka: https://reka-ui.com/docs/components/field
//   parts: Field (FieldRoot, FieldLabel, FieldDescription, FieldError); the control inside is a UiInput or UiTextarea
//   (FieldControl as-child on the native element).
// APG: none (label, help and error tied with aria-describedby; https://www.w3.org/WAI/tutorials/forms/labels/ and
//   https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)
// Keyboard: None of its own; a click on the label focuses the control.
//
//   <UiField :label="__('Notes')" :help="__('Shown to the host only.')" name="notes" optional>
//     <UiTextarea v-model="notes" data-testid="bf-notes" />
//   </UiField>
//   UiInput and UiTextarea build their own UiField from their label, help and error props, so a screen rarely
//   writes <UiField> itself.
//
// Messages: `error` (set by the screen, shown until the screen clears it) wins; then the server's message for this
// field `name` from the enclosing UiForm (until the user edits the field); then the field's own check (`required`,
// `validate`, and the native maxlength, type=email, min and max of the control), in plain words through __(),
// never the browser's own text. The error line has data-testid "<control testid>-error" (ux spec 44 section 5.5)
// and starts with a visually hidden "Error:" so it is not told by colour alone.
// Inside a UiForm, prefer the form's `errors` / `server-error` over `error`: `error` blocks the submit until the
// screen clears it, the form's errors clear themselves when the field is edited.
import type { InjectionKey } from 'vue'
import { computed, defineComponent, h, inject, onBeforeUnmount, onMounted } from 'vue'
import { FieldError, injectFieldRootContext } from 'reka-ui'
import type { FieldValidityState } from 'reka-ui'
import { __ } from '@/i18n'
import { UI_FORM_KEY } from './UiForm.vue'

export interface UiFieldContext {
  /** The first UiInput / UiTextarea inside claims the field; later ones build their own. */
  claim: () => boolean
}

export const UI_FIELD_KEY: InjectionKey<UiFieldContext> = Symbol('UiField')

type Control = HTMLInputElement | HTMLTextAreaElement

function nativeMessage(v: FieldValidityState, el: Control | null, required?: string, fallback?: string): string {
  if (v.valueMissing) return required || __('Fill in this field.')
  if (v.typeMismatch && el?.type === 'email') return __('Enter an email address like name@example.com.')
  if (v.typeMismatch && el?.type === 'url') return __('Enter the full address, starting with https://')
  if (v.tooLong && el && el.maxLength > 0) return __('Use {0} characters or fewer.', [el.maxLength])
  if (v.tooShort && el && el.minLength > 0) return __('Use at least {0} characters.', [el.minLength])
  if (v.rangeUnderflow && el && 'min' in el && el.min) return __('Enter {0} or more.', [el.min])
  if (v.rangeOverflow && el && 'max' in el && el.max) return __('Enter {0} or less.', [el.max])
  if (v.badInput) return __('Enter a number.')
  return fallback || __('Check this answer and try again.')
}

/** The error line; also tells the enclosing UiForm about the field. Lives inside FieldRoot to read its state. */
const FieldMessage = defineComponent({
  name: 'UiFieldMessage',
  props: {
    error: { type: String, default: undefined },
    label: { type: String, default: undefined },
    requiredMessage: { type: String, default: undefined },
    fallback: { type: String, default: undefined },
    testid: { type: String, default: undefined },
  },
  setup(props) {
    const ctx = injectFieldRootContext()
    const form = inject(UI_FORM_KEY, null)
    const control = (): Control | null =>
      typeof document === 'undefined' ? null : (document.getElementById(ctx.getControlId()) as Control | null)

    const messages = computed<string[]>(() => {
      if (props.error) return [props.error]
      if (ctx.serverErrors.value.length) return ctx.serverErrors.value
      if (!ctx.invalid.value) return []
      // An empty required field says so first; then the field's own check; then the native problem in plain words.
      if (ctx.validity.value.valueMissing) return [nativeMessage(ctx.validity.value, control(), props.requiredMessage, props.fallback)]
      if (ctx.validity.value.customError && ctx.validationErrors.value.length) return ctx.validationErrors.value
      return [nativeMessage(ctx.validity.value, control(), props.requiredMessage, props.fallback)]
    })

    let off: (() => void) | undefined
    onMounted(() => {
      off = form?.register({
        name: () => ctx.name.value,
        label: () => props.label,
        invalid: () => ctx.invalid.value,
        messages: () => messages.value,
        controlId: () => ctx.getControlId(),
        element: () => control(),
        focus: () => ctx.focusControl(),
      })
    })
    onBeforeUnmount(() => off?.())

    const testid = () => {
      const base = props.testid || control()?.getAttribute('data-testid')
      return base ? base + '-error' : undefined
    }

    return () =>
      h(
        FieldError,
        { as: 'p', class: 'text-sm font-medium text-danger', 'data-testid': testid() },
        { default: () => [h('span', { class: 'sr-only' }, __('Error:') + ' '), messages.value.join(' ')] },
      )
  },
})
</script>

<script setup lang="ts">
import { provide } from 'vue'
import { FieldDescription, FieldLabel, FieldRoot } from 'reka-ui'
import type { FieldValidateFn } from 'reka-ui'

defineOptions({ name: 'UiField' })

const props = defineProps<{
  label?: string
  /** A help line under the control. */
  help?: string
  /** A message set by the screen; shown (and the field invalid) until the screen clears it. */
  error?: string
  /** Matches the server's and the form's error keys, and the value's key in the form. */
  name?: string
  required?: boolean
  /** Adds "(optional)" to the label (mark the optional fields, not the required ones). */
  optional?: boolean
  disabled?: boolean
  hideLabel?: boolean
  /** Extra check, run on submit and, after a failed submit, when the field is left. Return a message or nothing. */
  validate?: FieldValidateFn
  /** Message for an empty required field, e.g. __('Enter your name.'). */
  requiredMessage?: string
  /** Message when the server names the field without saying why. */
  fallbackMessage?: string
  /** The control's data-testid; the error line gets "<testid>-error". Read from the control when not given. */
  testid?: string
}>()

let claimed = false
provide(UI_FIELD_KEY, {
  claim: () => (claimed ? false : (claimed = true)),
})
</script>

<template>
  <FieldRoot
    v-slot="{ invalid }"
    :name="name"
    :required="required"
    :disabled="disabled"
    :invalid="error ? true : undefined"
    :validate="validate"
    class="flex min-w-0 flex-col gap-1.5"
  >
    <FieldLabel v-if="label" class="text-sm font-medium text-ink" :class="hideLabel ? 'sr-only' : ''"
      >{{ label }}<span v-if="optional" class="font-normal text-ink-2">{{ ' ' + __('(optional)') }}</span></FieldLabel
    >
    <slot :invalid="invalid" />
    <FieldDescription v-if="help" class="text-sm text-ink-2">{{ help }}</FieldDescription>
    <FieldMessage
      :error="error || undefined"
      :label="label"
      :required-message="requiredMessage"
      :fallback="fallbackMessage"
      :testid="testid"
    />
  </FieldRoot>
</template>
