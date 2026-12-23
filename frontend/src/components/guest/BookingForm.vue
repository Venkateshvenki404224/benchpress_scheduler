<script setup lang="ts">
// Step 3 (owner fe2, T-31; ux spec 44 §4.1 item 5 and §4.3): "Back to times", the chosen time, name, email, the
// event type's questions, consent, the optional check and the Confirm button, all on the kit (UiForm, UiInput,
// UiTextarea, UiSelect, UiRadioGroup, UiCheckbox, UiLink, UiButton).
// Validation (plan 40 §8.4 rule 8): every field is checked when Confirm is pressed (the store's rules, our own
// words); after that a field is checked again when it is left, never while typing; a message goes away as soon as
// its field is right. Messages sit under their field and are tied to it (aria-describedby, aria-invalid). The values
// live in the booking store, so they survive 'That time was just taken', Back and a failed send.
// Confirm shows it is working (spinner, aria-busy) and cannot be pressed twice (disabled while sending, and the store
// ignores a second submit). A prefilled link (?name=&email=) fills both fields, so Confirm is the third decision.
import { computed, defineAsyncComponent, nextTick, onMounted, ref, watch } from 'vue'
import { UiButton, UiCheckbox, UiForm, UiInput, UiLink, UiRadioGroup, UiTextarea } from '@/components/ui'
import { boot } from '@/boot'
import { __, pageLocale } from '@/i18n'
import type { BookingStore } from '@/stores/booking'
import { zoneText } from '@/stores/booking'
import { safeUrl } from './guestKit'
import CaptchaCheck from './CaptchaCheck.vue'

// P-08: only an event type with a dropdown question needs the select; it is fetched when such a question is shown.
const UiSelect = defineAsyncComponent(() => import('@/components/ui/UiSelect.vue'))

const props = defineProps<{ store: BookingStore }>()
const emit = defineEmits<{ submit: []; back: [] }>()

const s = props.store
/** True after the first Confirm: from then on a field is checked again when it is left. */
const attempted = ref(false)
// A message goes away as soon as its field is right (not only on blur), so the layout does not jump under a tap.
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

// The chosen time, in the invitee's zone: "Thursday 17 December 2026" and "9:00 to 9:15 am, Asia/Kolkata (GMT+5:30)".
const whenDay = computed(() => {
  if (!s.start) return ''
  try {
    return new Intl.DateTimeFormat(pageLocale(), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: s.tz }).format(new Date(s.start))
  } catch {
    return ''
  }
})
const whenTime = computed(() => {
  if (!s.start) return ''
  const to = new Date(new Date(s.start).getTime() + (s.event?.duration_minutes || 0) * 60000).toISOString()
  return __('{0}, {1}', [__('{0} to {1}', [s.slotLabel(s.start), s.slotLabel(to)]), zoneText(s.tz, s.start)])
})

const typeOf = (t: string) => (t || '').toLowerCase().replace(/[\s_-]+/g, ' ')
function opts(o: string[]) {
  return o.map((x) => ({ value: x, label: x }))
}
const optional = (q: { label: string; required: boolean | number }) => (q.required ? q.label : `${q.label} (${__('optional')})`)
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

// The same rules as the store's (stores/booking.ts validate), one field at a time, for the check on leaving a field.
const EMAIL = /^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[^\s@<>]{2,}$/
function validateOne(field: string): string {
  if (field === 'name') {
    const v = s.name.trim()
    return !v ? __('Enter your name.') : v.length > 100 ? __('Use 100 characters or fewer.') : ''
  }
  if (field === 'email') {
    const v = s.email.trim()
    return !v ? __('Enter your email address.') : v.length > 254 || !EMAIL.test(v) ? __('Enter an email address like name@example.com.') : ''
  }
  const q = s.event?.questions.find((x) => 'q:' + x.key === field)
  if (!q) return ''
  const v = s.answers[q.key]
  const a = Array.isArray(v) ? v.join(', ') : String(v ?? '').trim()
  if (q.required && typeOf(q.type) === 'checkbox' && a !== 'Yes') return __('Tick this box to book.')
  if (q.required && !a) return __('Answer this question to book.')
  if (a && typeOf(q.type) === 'email' && !EMAIL.test(a)) return __('Enter an email address like name@example.com.')
  if (a.length > 1000) return __('Use 1000 characters or fewer.')
  return ''
}
/** Checks one field when it is left, once Confirm has been pressed (never before, never while typing). */
function touch(field: string) {
  if (!attempted.value) return
  const fresh = validateOne(field)
  if (fresh) s.fieldErrors[field] = fresh
  else delete s.fieldErrors[field]
}

async function onSubmit() {
  if (s.submitting) return
  attempted.value = true
  emit('submit')
  await nextTick()
  const bad = Object.keys(s.fieldErrors)[0]
  if (bad) {
    const el = root.value?.querySelector<HTMLElement>(
      `[data-field="${bad}"] input:not([type=hidden]), [data-field="${bad}"] textarea, [data-field="${bad}"] button, [data-field="${bad}"] [role=radio]`,
    )
    el?.focus()
  }
}
// The form opens after a tap on a time: focus goes to its heading, so a screen reader hears where it is and a phone
// does not raise its keyboard over Confirm (a prefilled link needs no typing). Tab then reaches Name.
const heading = ref<HTMLElement | null>(null)
function focusFirst() {
  heading.value?.focus()
}
onMounted(() => void nextTick(focusFirst))
defineExpose({ focusFirst })
</script>

<template>
  <div ref="root">
    <UiForm :summary="false" novalidate class="flex flex-col gap-4" data-testid="booking-form" @submit="onSubmit" @invalid="onSubmit">
      <div>
        <UiButton variant="quiet" size="touch" class="-ms-3 px-3" icon="lucide-chevron-left rtl:-scale-x-100" data-testid="form-back" @click="emit('back')">{{
          __('Back to times')
        }}</UiButton>
      </div>
      <div v-if="whenDay" class="rounded-control bg-sunk p-3 text-md text-ink" data-testid="form-when">
        <p class="font-semibold">{{ whenDay }}</p>
        <p class="tabular-nums text-ink-2">{{ whenTime }}</p>
      </div>
      <h2 ref="heading" tabindex="-1" class="text-lg font-semibold text-ink focus:outline-none" data-testid="form-heading">{{ __('Your details') }}</h2>

      <div data-field="name">
        <UiInput
          v-model="s.name"
          name="name"
          :label="__('Name')"
          size="touch"
          autocomplete="name"
          maxlength="100"
          aria-required="true"
          :error="s.fieldErrors.name"
          data-testid="bf-name"
          @blur="touch('name')"
        />
      </div>
      <div data-field="email">
        <UiInput
          v-model="s.email"
          name="email"
          :label="__('Email')"
          :help="__('We send the confirmation here.')"
          type="email"
          size="touch"
          autocomplete="email"
          inputmode="email"
          maxlength="254"
          aria-required="true"
          :error="s.fieldErrors.email"
          data-testid="bf-email"
          @blur="touch('email')"
        />
      </div>

      <div v-for="q in s.event?.questions || []" :key="q.key" :data-field="'q:' + q.key">
        <UiTextarea
          v-if="typeOf(q.type) === 'long text'"
          :model-value="String(s.answers[q.key] ?? '')"
          :name="'q:' + q.key"
          :label="q.label"
          :optional="!q.required"
          size="touch"
          :rows="4"
          maxlength="1000"
          :aria-required="q.required ? 'true' : undefined"
          :error="s.fieldErrors['q:' + q.key]"
          :data-testid="'bf-q-' + q.key"
          @update:model-value="(v: string) => (s.answers[q.key] = v)"
          @blur="touch('q:' + q.key)"
        />
        <UiSelect
          v-else-if="typeOf(q.type) === 'dropdown'"
          :model-value="String(s.answers[q.key] ?? '') || null"
          :options="opts(q.options)"
          :label="optional(q)"
          :placeholder="__('Choose')"
          size="touch"
          :error="s.fieldErrors['q:' + q.key]"
          :data-testid="'bf-q-' + q.key"
          @update:model-value="(v: string | number | null) => ((s.answers[q.key] = v ?? ''), touch('q:' + q.key))"
        />
        <UiRadioGroup
          v-else-if="typeOf(q.type) === 'radio'"
          :model-value="String(s.answers[q.key] ?? '') || null"
          :options="opts(q.options)"
          :label="optional(q)"
          :error="s.fieldErrors['q:' + q.key]"
          :data-testid="'bf-q-' + q.key"
          @update:model-value="(v: string | null) => ((s.answers[q.key] = v ?? ''), touch('q:' + q.key))"
        />
        <fieldset
          v-else-if="typeOf(q.type) === 'checkboxes'"
          :aria-invalid="s.fieldErrors['q:' + q.key] ? 'true' : undefined"
          :aria-describedby="s.fieldErrors['q:' + q.key] ? 'bf-q-' + q.key + '-error' : undefined"
          :data-testid="'bf-q-' + q.key"
        >
          <legend class="text-sm font-medium text-ink">{{ optional(q) }}</legend>
          <UiCheckbox
            v-for="o in q.options"
            :key="o"
            :model-value="checks(q.key).includes(o)"
            :label="o"
            @update:model-value="(v: boolean | 'indeterminate') => (toggle(q.key, o, v), touch('q:' + q.key))"
          />
          <p v-if="s.fieldErrors['q:' + q.key]" :id="'bf-q-' + q.key + '-error'" class="text-sm font-medium text-danger" :data-testid="'bf-q-' + q.key + '-error'">
            <span class="visually-hidden">{{ __('Error:') }} </span>{{ s.fieldErrors['q:' + q.key] }}
          </p>
        </fieldset>
        <UiCheckbox
          v-else-if="typeOf(q.type) === 'checkbox'"
          :model-value="s.answers[q.key] === 'Yes'"
          :label="q.label"
          :required="!!q.required"
          :error="s.fieldErrors['q:' + q.key]"
          :data-testid="'bf-q-' + q.key"
          @update:model-value="(v: boolean | 'indeterminate') => ((s.answers[q.key] = v === true ? 'Yes' : 'No'), touch('q:' + q.key))"
        />
        <UiInput
          v-else
          :model-value="String(s.answers[q.key] ?? '')"
          :name="'q:' + q.key"
          :label="q.label"
          :optional="!q.required"
          :type="typeOf(q.type) === 'email' ? 'email' : typeOf(q.type) === 'phone' ? 'tel' : 'text'"
          :inputmode="typeOf(q.type) === 'phone' ? 'tel' : undefined"
          :autocomplete="typeOf(q.type) === 'phone' ? 'tel' : undefined"
          size="touch"
          maxlength="1000"
          :aria-required="q.required ? 'true' : undefined"
          :error="s.fieldErrors['q:' + q.key]"
          :data-testid="'bf-q-' + q.key"
          @update:model-value="(v: string) => (s.answers[q.key] = v)"
          @blur="touch('q:' + q.key)"
        />
      </div>

      <!-- Honeypot: off screen and hidden from assistive tech, never in the Tab order; bots fill it, people do not. -->
      <div class="absolute -start-[9999px] size-0 overflow-hidden" aria-hidden="true">
        <UiInput v-model="s.website" :label="__('Website')" name="website" tabindex="-1" autocomplete="off" />
      </div>

      <div v-if="consentText" data-field="consent">
        <UiCheckbox v-model="s.consent" :error="s.fieldErrors.consent" required data-testid="bf-consent">
          {{ consentText }}
        </UiCheckbox>
      </div>
      <p v-if="privacy" class="text-sm">
        <UiLink :href="privacy" external standalone data-testid="bf-privacy">{{ __('Privacy policy') }}</UiLink>
      </p>

      <CaptchaCheck v-if="s.event?.captcha_site_key" :store="s" :site-key="s.event.captcha_site_key" />

      <p v-if="pending" class="text-sm text-ink-2">{{ __('The host confirms each request.') }}</p>

      <div class="flex flex-col gap-2 max-sm:sticky max-sm:bottom-0 max-sm:-mx-4 max-sm:border-t max-sm:border-line max-sm:bg-paper max-sm:px-4 max-sm:pb-[max(0.75rem,env(safe-area-inset-bottom))] max-sm:pt-3">
        <p v-if="s.formError" role="alert" class="rounded-control bg-danger-soft px-3 py-2 text-sm text-ink" data-testid="bf-error">
          <span class="visually-hidden">{{ __('Error:') }} </span>
          <template v-if="s.formError === 'offline'">{{ __('You are offline. Your answers are kept. Confirm again when you are back online.') }}</template>
          <template v-else-if="s.formError === 'ratelimited'">{{ __('Too many tries from this network. Wait a few minutes, then try again. Your answers are kept.') }}</template>
          <template v-else>{{ __('Your booking was not sent. Check your connection and try again. Your answers are kept.') }}</template>
        </p>
        <UiButton type="submit" variant="primary" size="touch" class="w-full" :loading="s.submitting" data-testid="bf-submit">
          {{ pending ? __('Request booking') : __('Confirm') }}
        </UiButton>
        <p class="text-sm text-ink-2">{{ __('Your confirmation email has links to reschedule or cancel.') }}</p>
      </div>
    </UiForm>
  </div>
</template>
