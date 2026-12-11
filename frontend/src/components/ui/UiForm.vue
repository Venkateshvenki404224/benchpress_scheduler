<script lang="ts">
// UiForm: a form whose fields check themselves the way plan 40 section 8.4 rule 8 and REQ STD-05 ask
// (https://design-system.service.gov.uk/patterns/validation/): on submit; after a failed submit a field is checked
// again when it is left; never while typing. Built on Reka FormRoot (31 D9, section 2.5.3).
// Reka: https://reka-ui.com/docs/components/form
//   parts: Form (FormRoot); fields are UiField / UiInput / UiTextarea (FieldRoot, FieldControl) inside it.
// APG: none (native form; https://www.w3.org/WAI/tutorials/forms/notifications/ and
//   https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html)
// Keyboard: Enter in a single-line field submits. After a failed submit focus moves to the summary when the form
//   has more than 3 fields (each line of the summary moves focus to its field), else to the first field with an error.
//
//   <UiForm :server-error="err" :errors="clientErrors" data-testid="invite-form" @submit="save">
//     <UiInput v-model="f.full_name" name="full_name" :label="__('Full name')" required data-testid="invite-name" />
//     <UiInput v-model="f.email" name="email" type="email" :label="__('Email')" required data-testid="invite-email" />
//     <UiButton type="submit" variant="primary" :label="__('Invite host')" />
//   </UiForm>
//
// How it works. Fields start in Reka's 'onSubmit' mode (nothing is checked before the first submit). On submit
// UiForm forgets the errors it was given, lets FormRoot check every field, then switches the form to 'onBlur' (a
// field is checked again when it is left; FieldRoot reads the mode through a computed, so it follows the change at
// run time: proved by __tests__/wave0b/UiForm.vitest.ts). `submit` is emitted only when every field passes.
// Errors from the screen (`errors`, a {field: message} object) and from the server (`serverError`: an ApiError
// whose data.fields is a list of names, api/_common.py:83-85, or a {name: message} dict, api/admin.py:73-89) go to
// FormRoot's `errors`; each shows by its field (matched on the field's `name`) until the user edits that field.
// Pass a NEW object each time: UiForm watches them deeply but only re-shows what changed.
// Typed values are never cleared: UiForm never resets a field and always prevents the browser's own submit.
import type { InjectionKey, Ref } from 'vue'
import { __ } from '@/i18n'

/** What a UiField tells its UiForm (registered from inside its FieldRoot). */
export interface UiFormField {
  name: () => string | undefined
  label: () => string | undefined
  invalid: () => boolean
  messages: () => string[]
  controlId: () => string
  element: () => HTMLElement | null
  focus: () => void
}

export interface UiFormContext {
  register: (field: UiFormField) => () => void
  /** True once the user has tried to submit: fields are then checked when they are left. */
  attempted: Ref<boolean>
}

export const UI_FORM_KEY: InjectionKey<UiFormContext> = Symbol('UiForm')

/** {field: [messages]} as Reka's FormRoot `errors` takes it. */
export type UiFieldErrors = Record<string, string[]>
export type UiErrorsInput = Record<string, string | string[] | null | undefined | false> | null | undefined

function list(v: unknown): string[] {
  if (Array.isArray(v)) return v.filter(Boolean).map(String)
  return v ? [String(v)] : []
}

/** Client errors in any of the shapes screens use today ({f: 'msg'}, {f: ['msg']}, empty values skipped). */
export function normaliseErrors(errors: UiErrorsInput): UiFieldErrors {
  const out: UiFieldErrors = {}
  for (const [k, v] of Object.entries(errors || {})) {
    const msgs = list(v)
    if (msgs.length) out[k] = msgs
  }
  return out
}

/**
 * The fields named by a server INVALID error, each with its message.
 *  - list: `sched_error.data.fields = ['slug']` and the message in `messages[0]` (api/_common.py:83-85);
 *  - dict: `sched_error.data.fields = {email: 'That address already has an account.'}` (api/admin.py:73-89).
 * A field the server named without a message gets `fallback`.
 */
export function fieldErrorsFrom(error: unknown, fallback = __('Check this answer and try again.')): UiFieldErrors {
  const e = error as { data?: { fields?: unknown }; messages?: unknown; message?: unknown } | null | undefined
  const fields = e?.data?.fields
  const out: UiFieldErrors = {}
  if (Array.isArray(fields)) {
    const msg = (Array.isArray(e?.messages) && e!.messages.find(Boolean)) || (typeof e?.message === 'string' && e.message) || fallback
    for (const name of fields) if (name) out[String(name)] = [String(msg)]
  } else if (fields && typeof fields === 'object') {
    for (const [name, v] of Object.entries(fields as Record<string, unknown>)) {
      const msgs = list(v)
      out[name] = msgs.length ? msgs : [fallback]
    }
  }
  return out
}
</script>

<script setup lang="ts">
import { computed, defineComponent, h, nextTick, provide, reactive, ref, shallowReactive, useAttrs, useId, watch } from 'vue'
import { FormRoot } from 'reka-ui'

defineOptions({ name: 'UiForm', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    /** The screen's own errors, {field name: message}. Shown by the field until it is edited. */
    errors?: UiErrorsInput
    /** The error a save threw (ApiError); its data.fields land on the named fields. */
    serverError?: unknown
    /** Force the summary on or off; by default it shows when the form has more than 3 fields. */
    summary?: boolean
    /** Heading of the summary. */
    summaryTitle?: string
    /** Message for a field the server named without one. */
    fallbackMessage?: string
  }>(),
  { summary: undefined },
)

const emit = defineEmits<{
  /** Every field passed; the screen saves now. */
  submit: [event: Event]
  /** A submit was stopped; the fields with errors, in page order. */
  invalid: [fields: { name?: string; label?: string; messages: string[] }[]]
}>()

const fields = shallowReactive(new Set<UiFormField>())
const attempted = ref(false)
const mode = computed(() => (attempted.value ? 'onBlur' : 'onSubmit'))

// One object for the whole life of the form (FormRoot's `errors`): read per key by each FieldRoot, so a change to
// one field's messages does not re-show another field's message that the user already cleared by editing.
const rekaErrors = reactive<UiFieldErrors>({})
let awaitingErrors = false

function same(a: string[] | undefined, b: string[]) {
  return !!a && a.length === b.length && a.every((m, i) => m === b[i])
}

function incoming(): UiFieldErrors {
  const out = normaliseErrors(props.errors)
  for (const [k, msgs] of Object.entries(fieldErrorsFrom(props.serverError, props.fallbackMessage || undefined))) {
    out[k] = [...(out[k] || []), ...msgs.filter((m) => !(out[k] || []).includes(m))]
  }
  return out
}

function sync() {
  const next = incoming()
  for (const k of Object.keys(rekaErrors)) if (!(k in next)) delete rekaErrors[k]
  for (const [k, msgs] of Object.entries(next)) if (!same(rekaErrors[k], msgs)) rekaErrors[k] = msgs
}

watch(
  () => [props.errors, props.serverError],
  () => {
    sync()
    if (awaitingErrors && Object.keys(rekaErrors).length) {
      awaitingErrors = false
      attempted.value = true
      focusAfterFailure()
    }
  },
  { deep: true, immediate: true },
)

function order(list: UiFormField[]) {
  return list.sort((a, b) => {
    const ea = a.element()
    const eb = b.element()
    if (!ea || !eb) return 0
    return ea.compareDocumentPosition(eb) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1
  })
}

const invalidFields = () => order([...fields].filter((f) => f.invalid()))
const useSummary = computed(() => props.summary ?? fields.size > 3)
const summaryItems = computed(() =>
  invalidFields()
    .map((f) => ({ field: f, id: f.controlId(), label: f.label(), message: f.messages()[0] || '' }))
    .filter((i) => i.message),
)
const showSummary = computed(() => useSummary.value && attempted.value && summaryItems.value.length > 0)

const attrs = useAttrs()
const summaryTestid = computed(() => (attrs['data-testid'] ? String(attrs['data-testid']) + '-summary' : 'form-summary'))
const summaryEl = ref<HTMLElement | null>(null)
const titleId = 'ui-form-sum-' + useId()

async function focusAfterFailure() {
  await nextTick()
  if (useSummary.value && summaryEl.value) summaryEl.value.focus()
  else invalidFields()[0]?.focus()
}

function onSubmit(event: Event, rekaSubmit: unknown) {
  event.preventDefault()
  // Re-check on every submit: what the screen or server said last time is forgotten until it says it again.
  awaitingErrors = false
  for (const k of Object.keys(rekaErrors)) delete rekaErrors[k]
  // FormRoot: counts the submit, validates every field, focuses the first wrong one.
  for (const fn of ([] as unknown[]).concat(rekaSubmit)) if (typeof fn === 'function') fn(event)
  attempted.value = true
  const bad = invalidFields()
  if (bad.length) {
    emit(
      'invalid',
      bad.map((f) => ({ name: f.name(), label: f.label(), messages: f.messages() })),
    )
    if (useSummary.value) focusAfterFailure()
    return
  }
  awaitingErrors = true
  emit('submit', event)
}

// FormRoot renders this as its element: the native <form>, with UiForm's handler wrapped around FormRoot's own, so
// the order (forget old errors, FormRoot checks, UiForm decides) does not depend on listener order.
const FormEl = defineComponent({
  name: 'UiFormElement',
  inheritAttrs: false,
  setup(_, { attrs, slots }) {
    return () => h('form', { ...attrs, onSubmit: (e: Event) => onSubmit(e, attrs.onSubmit) }, slots.default?.())
  },
})

provide(UI_FORM_KEY, {
  register(field) {
    fields.add(field)
    return () => fields.delete(field)
  },
  attempted,
})

function focusSummary() {
  summaryEl.value?.focus()
}

const root = ref<{ validate?: () => boolean } | null>(null)

defineExpose({
  /** Checks every field now (as a submit does, without saving) and returns whether all pass. */
  validate: () => {
    root.value?.validate?.()
    attempted.value = true
    return invalidFields().length === 0
  },
  focusSummary,
  attempted,
})
</script>

<template>
  <FormRoot ref="root" :as="FormEl" :errors="rekaErrors" :validation-mode="mode" v-bind="$attrs">
    <div
      v-if="showSummary"
      ref="summaryEl"
      class="mb-5 rounded-control bg-danger-soft p-4 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
      tabindex="-1"
      :aria-labelledby="titleId"
      :data-testid="summaryTestid"
    >
      <div role="alert">
        <p :id="titleId" class="font-semibold text-danger">{{ summaryTitle || __('Some answers need a change') }}</p>
        <ul class="mt-2 flex flex-col gap-1">
          <li v-for="item in summaryItems" :key="item.id">
            <a
              :href="'#' + item.id"
              class="inline-flex min-h-6 items-center text-danger underline hover:decoration-2 active:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
              @click.prevent="item.field.focus()"
              >{{ item.label ? __('{0}: {1}', [item.label, item.message]) : item.message }}</a
            >
          </li>
        </ul>
      </div>
    </div>
    <slot :attempted="attempted" />
  </FormRoot>
</template>
