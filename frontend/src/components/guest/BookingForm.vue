<script setup lang="ts">
// Step 3: name, email, the event type's questions, consent and the Confirm button. Inline validation: a field is
// checked when the visitor leaves it, and every field when Confirm is pressed (the first wrong one takes focus).
// The values live in the booking store, so they survive 'That time was just taken', Back and a failed send.
import { computed, defineAsyncComponent, nextTick, ref, watch } from 'vue'
import { UiCheckbox, UiInput, UiRadioGroup } from '@/components/ui'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { connection } from '@/stores/ui'
import type { BookingStore } from '@/stores/booking'
import { safeUrl } from './guestKit'
import CaptchaCheck from './CaptchaCheck.vue'
import { zoneText } from '@/stores/booking'

// P-08: only an event type with a dropdown question needs the select; it is fetched when such a question is shown.
const UiSelect = defineAsyncComponent(() => import('@/components/ui/UiSelect.vue'))

const props = defineProps<{ store: BookingStore }>()
const emit = defineEmits<{ submit: []; back: [] }>()

const s = props.store
// An error goes away as soon as the field is right (not only on blur), so the layout does not jump under a tap.
watch(
  () => [s.consent, s.name, s.email, s.captcha, JSON.stringify(s.answers)],
  () => {
    for (const k of Object.keys(s.fieldErrors)) {
      if (k === 'captcha' ? s.captcha : k === 'consent' ? s.consent : !validateOne(k)) delete s.fieldErrors[k]
    }
  },
)
const root = ref<HTMLElement | null>(null)
const consentText = computed(() => String(boot.consent_text || '').trim())
const privacy = computed(() => safeUrl(boot.privacy_url))
const pending = computed(() => !!s.event?.requires_confirmation)
// "Monday, 7 December 2026 · 10:00 - 10:30 AM (IST)": long date, time range and zone, in the invitee's zone.
const when = computed(() => {
  if (!s.start) return ''
  try {
    const from = new Date(s.start)
    const to = new Date(from.getTime() + (s.event?.duration_minutes || 0) * 60000)
    const day = new Intl.DateTimeFormat(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: s.tz }).format(from)
    return `${day}`
      + ` · ${s.slotLabel(s.start)} - ${s.slotLabel(to.toISOString())}, ${zoneText(s.tz, s.start)}`
  } catch {
    return s.slotLabel(s.start)
  }
})

const typeOf = (t: string) => (t || '').toLowerCase().replace(/[\s_-]+/g, ' ')
function opts(o: string[]) {
  return o.map((x) => ({ value: x, label: x }))
}
function checks(key: string): string[] {
  const v = s.answers[key]
  return Array.isArray(v) ? (v as string[]) : []
}
function toggle(key: string, option: string, on: boolean | 'indeterminate') {
  const cur = new Set(checks(key))
  if (on === true) cur.add(option)
  else cur.delete(option)
  s.answers[key] = [...cur]
}

// Blur validation: run the same rules, show only this field's message.
function touch(field: string) {
  const all = s.fieldErrors
  const fresh = validateOne(field)
  if (fresh) all[field] = fresh
  else delete all[field]
}
function validateOne(field: string): string {
  const EMAIL = /^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[^\s@<>]{2,}$/
  if (field === 'name') return s.name.trim() ? '' : __('Enter your name.')
  if (field === 'email') {
    const v = s.email.trim()
    return !v ? __('Enter your email address.') : !EMAIL.test(v) ? __('Enter an email address like name@example.com.') : ''
  }
  const q = s.event?.questions.find((x) => 'q:' + x.key === field)
  if (!q) return ''
  const v = s.answers[q.key]
  const a = Array.isArray(v) ? v.join(', ') : String(v ?? '').trim()
  if (q.required && (!a || (typeOf(q.type) === 'checkbox' && a !== 'Yes'))) return __('This answer is needed.')
  if (a && typeOf(q.type) === 'email' && !EMAIL.test(a)) return __('Enter an email address like name@example.com.')
  return ''
}

async function onSubmit() {
  if (connection.offline) return
  emit('submit')
  await nextTick()
  const bad = Object.keys(s.fieldErrors)[0]
  if (bad) {
    const el = root.value?.querySelector<HTMLElement>(`[data-field="${bad}"] input, [data-field="${bad}"] textarea, [data-field="${bad}"] [role=combobox], [data-field="${bad}"] button, [data-field="${bad}"] [role=radio]`)
    el?.focus()
  }
}
function focusFirst() {
  root.value?.querySelector<HTMLElement>('input')?.focus()
}
defineExpose({ focusFirst })
</script>

<template>
  <form ref="root" class="space-y-4" novalidate data-testid="booking-form" @submit.prevent="onSubmit">
    <button type="button" class="btn btn-link -ml-1 min-h-11 gap-1 px-1" data-testid="form-back" @click="emit('back')">
      <span class="lucide-chevron-left size-4" aria-hidden="true"></span>{{ __('Back to times') }}
    </button>
    <h2 class="text-bc-title text-ink">{{ __('Your details') }}</h2>
    <p v-if="when" class="flex items-start gap-2 rounded-md bg-primary-light px-3 py-2 text-sm font-semibold text-ink" data-testid="form-when">
      <span class="lucide-calendar-check mt-0.5 size-4 shrink-0 text-primary-strong" aria-hidden="true"></span>
      <span class="min-w-0 break-words">{{ when }}</span>
    </p>

    <div data-field="name">
      <UiInput
        v-model="s.name"
        :label="__('Name')"
        size="lg"
        autocomplete="name"
        maxlength="100"
        required
        :error="s.fieldErrors.name"
        data-testid="bf-name"
        @blur="touch('name')"
      />
    </div>
    <div data-field="email">
      <UiInput
        v-model="s.email"
        :label="__('Email')"
        type="email"
        size="lg"
        autocomplete="email"
        inputmode="email"
        maxlength="254"
        required
        :error="s.fieldErrors.email"
        data-testid="bf-email"
        @blur="touch('email')"
      />
    </div>

    <div v-for="q in s.event?.questions || []" :key="q.key" :data-field="'q:' + q.key">
      <template v-if="typeOf(q.type) === 'long text'">
        <label :for="'q-' + q.key" class="form-label">{{ q.label }}<span v-if="!q.required" class="font-normal text-ink-muted"> ({{ __('optional') }})</span></label>
        <textarea
          :id="'q-' + q.key"
          :value="String(s.answers[q.key] ?? '')"
          rows="4"
          maxlength="1000"
          class="form-textarea min-h-[96px] w-full text-base"
          :class="s.fieldErrors['q:' + q.key] ? 'border-danger-solid' : ''"
          :aria-invalid="s.fieldErrors['q:' + q.key] ? 'true' : undefined"
          :aria-required="q.required ? 'true' : undefined"
          :data-testid="'bf-q-' + q.key"
          @input="s.answers[q.key] = ($event.target as HTMLTextAreaElement).value"
          @blur="touch('q:' + q.key)"
        ></textarea>
        <p v-if="s.fieldErrors['q:' + q.key]" class="form-error">{{ s.fieldErrors['q:' + q.key] }}</p>
      </template>
      <UiSelect
        v-else-if="typeOf(q.type) === 'dropdown'"
        :model-value="String(s.answers[q.key] ?? '') || null"
        :options="opts(q.options)"
        :label="q.required ? q.label : q.label + ' (' + __('optional') + ')'"
        :placeholder="__('Choose')"
        size="lg"
        :error="s.fieldErrors['q:' + q.key]"
        :data-testid="'bf-q-' + q.key"
        @update:model-value="(v: string | number | null) => ((s.answers[q.key] = v ?? ''), touch('q:' + q.key))"
      />
      <UiRadioGroup
        v-else-if="typeOf(q.type) === 'radio'"
        :model-value="String(s.answers[q.key] ?? '') || null"
        :options="opts(q.options)"
        :label="q.required ? q.label : q.label + ' (' + __('optional') + ')'"
        :error="s.fieldErrors['q:' + q.key]"
        @update:model-value="(v: string | null) => ((s.answers[q.key] = v ?? ''), touch('q:' + q.key))"
      />
      <fieldset v-else-if="typeOf(q.type) === 'checkboxes'">
        <legend class="form-label">{{ q.required ? q.label : q.label + ' (' + __('optional') + ')' }}</legend>
        <UiCheckbox
          v-for="o in q.options"
          :key="o"
          :model-value="checks(q.key).includes(o)"
          :label="o"
          @update:model-value="(v: boolean | 'indeterminate') => toggle(q.key, o, v)"
        />
        <p v-if="s.fieldErrors['q:' + q.key]" class="form-error">{{ s.fieldErrors['q:' + q.key] }}</p>
      </fieldset>
      <UiCheckbox
        v-else-if="typeOf(q.type) === 'checkbox'"
        :model-value="s.answers[q.key] === 'Yes'"
        :label="q.label"
        :required="!!q.required"
        :error="s.fieldErrors['q:' + q.key]"
        @update:model-value="(v: boolean | 'indeterminate') => ((s.answers[q.key] = v === true ? 'Yes' : 'No'), touch('q:' + q.key))"
      />
      <UiInput
        v-else
        :model-value="String(s.answers[q.key] ?? '')"
        :label="q.required ? q.label : q.label + ' (' + __('optional') + ')'"
        :type="typeOf(q.type) === 'email' ? 'email' : typeOf(q.type) === 'phone' ? 'tel' : 'text'"
        :inputmode="typeOf(q.type) === 'phone' ? 'tel' : undefined"
        size="lg"
        maxlength="1000"
        :error="s.fieldErrors['q:' + q.key]"
        :data-testid="'bf-q-' + q.key"
        @update:model-value="(v: string) => (s.answers[q.key] = v)"
        @blur="touch('q:' + q.key)"
      />
    </div>

    <!-- Honeypot: invisible to people, tempting to bots. -->
    <div class="absolute -left-[9999px] h-0 w-0 overflow-hidden" aria-hidden="true">
      <label>Website <input v-model="s.website" type="text" name="website" tabindex="-1" autocomplete="off" /></label>
    </div>

    <div v-if="consentText" data-field="consent">
      <UiCheckbox
        v-model="s.consent"
        :error="s.fieldErrors.consent"
        required
        data-testid="bf-consent"
      >
        {{ consentText }}
      </UiCheckbox>
    </div>
    <p v-if="privacy" class="text-sm">
      <a :href="privacy" target="_blank" rel="noopener noreferrer" class="link" data-testid="bf-privacy">{{ __('Privacy policy') }}</a>
    </p>

    <CaptchaCheck v-if="s.event?.captcha_site_key" :store="s" :site-key="s.event.captcha_site_key" />

    <p v-if="s.formError === 'error'" role="alert" class="rounded-md bg-bc-danger-bg px-3 py-2 text-sm text-bc-danger-ink" data-testid="bf-error">
      {{ __('We could not send your booking. Check your connection and try again. Your answers are kept.') }}
    </p>
    <p v-else-if="s.formError === 'ratelimited'" role="alert" class="rounded-md bg-bc-warning-bg px-3 py-2 text-sm text-bc-warning-ink">
      {{ __('Too many tries. Please wait a few minutes and try again.') }}
    </p>
    <p v-if="pending" class="text-sm text-ink-muted">{{ __('The host will confirm your request.') }}</p>

    <div class="max-sm:sticky max-sm:bottom-0 max-sm:-mx-4 max-sm:border-t max-sm:border-line max-sm:bg-surface max-sm:px-4 max-sm:pb-[max(0.75rem,env(safe-area-inset-bottom))] max-sm:pt-3">
      <button
        type="submit"
        class="btn btn-primary btn-lg min-h-14 w-full justify-center"
        :disabled="s.submitting || connection.offline"
        :aria-busy="s.submitting ? 'true' : undefined"
        data-testid="bf-submit"
      >
        <span v-if="s.submitting" class="lucide-loader-circle size-5 animate-spin" aria-hidden="true"></span>
        {{ pending ? __('Request booking') : __('Confirm') }}
      </button>
      <p v-if="connection.offline" class="mt-2 text-center text-sm text-ink-muted" role="status">{{ __('You are offline') }}</p>
    </div>
  </form>
</template>
