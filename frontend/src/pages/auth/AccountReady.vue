<script setup lang="ts">
// /welcome: a signed-in account with no Scheduler role yet, such as a fresh sign-up (www/welcome.py). A calm page,
// not an error: the account is ready, and a Scheduler admin in the workspace gives access (no admin is named, as
// everywhere in the app). "Check again" asks /welcome without following its redirect: the server redirects only
// once the account has a Scheduler role, and then the page opens Scheduler; otherwise it says nothing changed yet.
// "Sign out" is Frappe's own /api/method/logout.
import { ref } from 'vue'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { UiButton } from '@/components/ui'
import { pageTitleFor } from '@/stores/branding'
import { UNREACHABLE, frappeCall, go } from '@/lib/auth'

const auth = boot.auth || {}
const email = auth.email || boot.user || ''
const status = ref('')
const checking = ref(false)
const leaving = ref(false)
document.title = pageTitleFor(__('Your account is ready'))

async function checkAgain() {
  status.value = ''
  checking.value = true
  try {
    const res = await fetch('/welcome', { credentials: 'same-origin', redirect: 'manual', headers: { Accept: 'text/html' } })
    if (res.type === 'opaqueredirect' || (res.status >= 300 && res.status < 400)) {
      go('/scheduler')
      return
    }
    status.value = __('No access yet. A Scheduler admin in your workspace gives it.')
  } catch {
    status.value = UNREACHABLE()
  } finally {
    checking.value = false
  }
}

async function signOut() {
  leaving.value = true
  try {
    await frappeCall('logout', {})
  } catch {
    // signed out or not, the sign-in page is the next step
  }
  go('/login')
}
</script>

<template>
  <section class="auth-view" aria-labelledby="auth-h" data-testid="account-ready">
    <h1 id="auth-h" tabindex="-1" class="text-2xl font-semibold text-ink outline-none">{{ __('Your account is ready') }}</h1>
    <p v-if="email" class="mt-2 text-ink-2" data-testid="account-ready-email">{{ __('You are signed in as {0}.', [email]) }}</p>

    <div class="mt-10 grid gap-3 rounded-surface border border-line bg-paper-2 p-6">
      <p class="font-semibold text-ink">{{ __('A Scheduler admin gives you access') }}</p>
      <p class="text-ink-2">
        {{ __('To use Scheduler, your account needs access. A Scheduler admin in your workspace gives it. After that, select Check again.') }}
      </p>
    </div>

    <div class="mt-6 grid gap-3">
      <UiButton
        variant="primary"
        size="touch"
        class="auth-48 w-full"
        :label="__('Check again')"
        :loading="checking"
        :loading-text="__('Checking')"
        data-testid="account-ready-check"
        @click="checkAgain"
      />
      <p class="text-sm text-ink-2" :class="status ? '' : 'sr-only'" role="status" data-testid="account-ready-status">{{ status }}</p>
      <UiButton
        size="touch"
        class="auth-48 w-full"
        :label="__('Sign out')"
        :loading="leaving"
        :loading-text="__('Signing out')"
        data-testid="account-ready-signout"
        @click="signOut"
      />
    </div>
  </section>
</template>
