<script setup lang="ts">
// The set-password page (/update-password), in the sign-in page's look, on Frappe's own logic:
//   ?key=...               from the invite and reset emails: set a password (no current password asked)
//   ?key=...&password_expired=1  the same, after Frappe's password expiry
//   no key, signed in      change the password: the current one is asked
//   no key, signed out     the link is not complete: ask for a new one
// It posts to frappe.core.doctype.user.user.update_password (logout_all_sessions=1, as Frappe's page does) and,
// when the site's password policy is on, asks test_password_strength for a word on the strength.
// Answers (lib/auth.ts passwordOutcome): 410 a used or expired link, 401 a wrong current password, a policy error
// on the new password. On success Frappe signs the person in; the page then opens their home (through /welcome
// for a /scheduler address, so an account without a Scheduler role gets the calm page, not the not-allowed one).
import { computed, nextTick, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { UiButton, UiForm, UiLink } from '@/components/ui'
import AuthAlert from '@/components/auth/AuthAlert.vue'
import AuthDone from '@/components/auth/AuthDone.vue'
import PasswordField from '@/components/auth/PasswordField.vue'
import { pageTitleFor } from '@/stores/branding'
import { OFFLINE, UNREACHABLE, frappeCall, go, isOffline, passwordOutcome, strengthWord } from '@/lib/auth'

const auth = boot.auth || {}
const params = new URLSearchParams(window.location.search)
const key = params.get('key') || ''
const expiredPassword = !!params.get('password_expired')
const mode: 'key' | 'change' | 'missing' = key ? 'key' : auth.signed_in ? 'change' : 'missing'

const state = ref<'form' | 'expired' | 'done'>('form')
const form = reactive({ old: '', next: '', confirm: '' })
const errors = ref<Record<string, string>>({})
const alert = ref('')
const busy = ref(false)
const strength = ref('')
const heading = ref<HTMLElement | null>(null)
const done = ref<InstanceType<typeof AuthDone> | null>(null)

const title = computed(() => {
  if (state.value === 'expired' || mode === 'missing') return __('This link no longer works')
  if (state.value === 'done') return __('Password set')
  if (mode === 'change') return __('Change your password')
  return expiredPassword ? __('Set a new password') : __('Set your password')
})
watch(title, (t) => (document.title = pageTitleFor(t)), { immediate: true })

const sub = computed(() => {
  if (state.value === 'expired') return __('The link has expired or was used before. Ask for a new one.')
  if (mode === 'missing') return __('Open the link in your email again, or ask for a new one.')
  if (expiredPassword) return __('Your password has expired. Set a new one.')
  return auth.email ? __('For {0}.', [auth.email]) : ''
})

const checkNew = (v: unknown) => {
  const s = String(v ?? '')
  if (!s) return __('Enter a new password.')
  if (mode === 'change' && s === form.old) return __('Use a password that is not your current one.')
  return undefined
}
const checkConfirm = (v: unknown) => {
  const s = String(v ?? '')
  if (!s) return __('Type the new password again.')
  return s === form.next ? undefined : __('The passwords do not match.')
}

// A word on the strength, from Frappe's own check, while the new password is typed (only with the policy on).
let timer: ReturnType<typeof setTimeout> | undefined
watch(
  () => form.next,
  (value) => {
    clearTimeout(timer)
    if (!auth.password_policy || !value) {
      strength.value = ''
      return
    }
    timer = setTimeout(async () => {
      try {
        const r = await frappeCall('frappe.core.doctype.user.user.test_password_strength', { new_password: value })
        if (form.next === value) strength.value = strengthWord(r.json?.message?.score)
      } catch {
        strength.value = ''
      }
    }, 400)
  },
)
onBeforeUnmount(() => clearTimeout(timer))

async function focusHeading() {
  await nextTick()
  heading.value?.focus()
}

async function save() {
  alert.value = ''
  errors.value = {}
  if (isOffline()) {
    alert.value = OFFLINE()
    return
  }
  busy.value = true
  try {
    const r = await frappeCall('frappe.core.doctype.user.user.update_password', {
      key,
      old_password: mode === 'change' ? form.old : '',
      new_password: form.next,
      logout_all_sessions: '1',
    })
    const out = passwordOutcome(r)
    if (out.kind === 'done') {
      state.value = 'done'
      await nextTick()
      done.value?.focus()
      go(out.to)
    } else if (out.kind === 'expired') {
      state.value = 'expired'
      focusHeading()
    } else if (out.kind === 'field') errors.value = { [out.field]: out.text }
    else alert.value = out.text
  } catch {
    alert.value = UNREACHABLE()
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="auth-view" aria-labelledby="auth-h" data-testid="set-password">
    <h1 id="auth-h" ref="heading" tabindex="-1" class="text-2xl font-semibold text-ink outline-none focus-visible:rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-focus">
      {{ title }}
    </h1>
    <p v-if="sub" class="mt-2 text-ink-2" data-testid="set-password-sub">{{ sub }}</p>

    <template v-if="state === 'form' && mode !== 'missing'">
      <UiForm :errors="errors" :summary="false" class="mt-10 grid gap-6" data-testid="set-password-form" @submit="save">
        <PasswordField
          v-if="mode === 'change'"
          v-model="form.old"
          name="old_password"
          :label="__('Current password')"
          autocomplete="current-password"
          :required-message="__('Enter your current password.')"
          :readonly="busy"
          data-testid="pw-old"
        />
        <div class="grid gap-2">
          <PasswordField
            v-model="form.next"
            name="new_password"
            :label="__('New password')"
            autocomplete="new-password"
            :required-message="__('Enter a new password.')"
            :validate="checkNew"
            :help="__('At least 8 characters, with a number or a symbol.')"
            :readonly="busy"
            caps-hint
            data-testid="pw-new"
          />
          <p class="text-sm text-ink-2" :class="strength ? '' : 'sr-only'" aria-live="polite" data-testid="pw-strength">
            {{ strength ? __('Strength: {0}', [strength]) : '' }}
          </p>
        </div>
        <PasswordField
          v-model="form.confirm"
          name="confirm_password"
          :label="__('Type it again')"
          autocomplete="new-password"
          :required-message="__('Type the new password again.')"
          :validate="checkConfirm"
          :readonly="busy"
          data-testid="pw-confirm"
        />
        <AuthAlert :text="alert" data-testid="set-password-alert" />
        <UiButton
          type="submit"
          variant="primary"
          size="touch"
          class="auth-48 w-full"
          :label="__('Save password')"
          :loading="busy"
          :loading-text="__('Saving')"
          data-testid="set-password-submit"
        />
      </UiForm>
    </template>

    <AuthDone v-else-if="state === 'done'" ref="done" :text="__('Your password is set. Opening your dashboard.')" />

    <div v-else class="mt-10">
      <UiButton href="/login#forgot" variant="primary" size="touch" class="auth-48 w-full" :label="__('Ask for a new link')" data-testid="set-password-new-link" />
    </div>

    <p v-if="state !== 'done'" class="mt-10">
      <UiLink v-if="mode === 'change'" href="/welcome" standalone data-testid="set-password-back">{{ __('Back to your dashboard') }}</UiLink>
      <UiLink v-else href="/login" standalone data-testid="set-password-back">{{ __('Back to sign in') }}</UiLink>
    </p>
  </section>
</template>
