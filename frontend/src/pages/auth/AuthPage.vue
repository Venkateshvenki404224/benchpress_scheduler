<script setup lang="ts">
// The sign-in shell (docs/login-override/README.md; the design is landing/login.html, rebuilt on the kit and the
// app's tokens). One layout for the three pages the server can render (boot.page, auth_pages.py):
//   login            /login (and "/" for a signed-out visitor): sign in, create an account, reset the password
//   update-password  /update-password: set a password from an invite or reset email, or change it
//   welcome          /welcome: a signed-in account with no Scheduler role yet
// The form column (max 400 px) comes first in reading and tab order; the art panel follows, aria-hidden, from
// 961 px only. Light and dark follow the device (stores/branding.ts, kind 'auth') and the tenant colour comes
// from the branding record through brand.js. Inputs and the main button are 48 px tall.
import { computed } from 'vue'
import { boot } from '@/boot'
import { UiLink } from '@/components/ui'
import AuthArt from '@/components/auth/AuthArt.vue'
import { dirOf } from '@/components/ui/UiProvider.vue'
import { logoUrl, markUrl, markInitials, orgName } from '@/stores/branding'
import AccountReady from './AccountReady.vue'
import SetPassword from './SetPassword.vue'
import SignIn from './SignIn.vue'

const lang = boot.lang || 'en'
document.documentElement.lang = lang
document.documentElement.dir = dirOf(lang)

const view = computed(() => (boot.page === 'update-password' ? SetPassword : boot.page === 'welcome' ? AccountReady : SignIn))
const logo = computed(() => logoUrl())
const mark = computed(() => markUrl())
const powered = boot.show_powered_by !== false
</script>

<template>
  <div class="auth-root" data-testid="auth-page">
    <UiLink href="#main" class="skip">{{ __('Skip to the form') }}</UiLink>
    <div class="scene" aria-hidden="true">
      <div class="scene-grid"></div>
      <div class="light light-1"></div>
      <div class="light light-2"></div>
    </div>

    <div class="auth">
      <div class="auth-main">
        <div class="flex min-h-11 items-center gap-3 justify-self-start text-ink" data-testid="auth-tenant">
          <img v-if="logo" :src="logo" :alt="orgName()" class="h-8 w-auto max-w-[14rem] object-contain" />
          <template v-else>
            <img v-if="mark" :src="mark" alt="" width="32" height="32" class="size-8 rounded-control" />
            <span
              v-else
              class="grid size-8 place-items-center rounded-control bg-accent text-sm font-semibold text-accent-ink"
              aria-hidden="true"
              >{{ markInitials() }}</span
            >
            <span class="text-lg font-semibold">{{ orgName() }}</span>
          </template>
        </div>

        <main id="main" class="form-wrap">
          <component :is="view" />
        </main>

        <footer class="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 text-sm text-ink-2">
          <span v-if="powered">{{ __('Powered by Benchpress Scheduler') }}</span>
          <UiLink href="/book" tone="muted" standalone data-testid="auth-book">{{ __('Book a meeting instead') }}</UiLink>
        </footer>
      </div>

      <AuthArt />
    </div>
  </div>
</template>

<style scoped>
.auth-root {
  min-height: 100svh;
  background: var(--color-paper);
  color: var(--color-ink);
  overflow-x: clip;
}
.skip {
  position: absolute;
  inset-inline-start: var(--space-md);
  top: -100px;
  z-index: 10;
  padding: var(--space-xs) var(--space-md);
  border-radius: var(--radius-control);
  background: var(--color-paper-2);
}
.skip:focus-visible {
  top: var(--space-md);
}

/* the background: the landing page's depth, in token colours */
.scene {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
}
.scene-grid {
  position: absolute;
  inset: 0;
  --faint: color-mix(in oklab, var(--color-edge) 14%, transparent);
  background-image: linear-gradient(var(--faint) 1px, transparent 1px), linear-gradient(90deg, var(--faint) 1px, transparent 1px);
  background-size: 72px 72px;
  -webkit-mask-image: radial-gradient(ellipse at 30% 30%, black 0%, transparent 75%);
  mask-image: radial-gradient(ellipse at 30% 30%, black 0%, transparent 75%);
}
.light {
  position: absolute;
  width: 70vmax;
  height: 70vmax;
  border-radius: 50%;
}
.light-1 {
  left: -25vmax;
  top: -30vmax;
  background: radial-gradient(circle, color-mix(in oklab, var(--color-edge) 28%, transparent) 0%, transparent 62%);
  animation: drift-1 38s var(--ease-in-out) infinite alternate;
}
.light-2 {
  right: -25vmax;
  bottom: -30vmax;
  background: radial-gradient(circle, color-mix(in oklab, var(--color-warn) 12%, transparent) 0%, transparent 62%);
  animation: drift-2 46s var(--ease-in-out) infinite alternate;
}
@keyframes drift-1 {
  to {
    transform: translate(24vmax, 20vmax) scale(1.1);
  }
}
@keyframes drift-2 {
  to {
    transform: translate(-26vmax, -22vmax) scale(1.1);
  }
}

/* layout: the form, then the art */
.auth {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 5fr) minmax(0, 6fr);
  min-height: 100svh;
}
.auth-main {
  display: grid;
  grid-template-rows: auto 1fr auto;
  padding: var(--space-lg) clamp(20px, 5vw, 72px);
}
.form-wrap {
  align-self: center;
  width: 100%;
  max-width: 400px;
  padding-block: var(--space-2xl);
}
/* 48 px inputs and main buttons (docs/login-override §4), also under a coarse pointer */
.auth-main :deep(.auth-48) {
  min-height: 3rem;
}
.auth-main :deep(.auth-view) {
  animation: fade-up var(--dur-long) var(--ease-out);
}
@keyframes fade-up {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
}
@media (max-width: 960px) {
  .auth {
    grid-template-columns: minmax(0, 1fr);
  }
  .form-wrap {
    justify-self: center;
  }
}
@media (max-width: 480px) {
  .form-wrap {
    padding-block: var(--space-xl);
  }
}
@media (prefers-reduced-motion: reduce) {
  .light,
  .auth-main :deep(.auth-view) {
    animation: none;
  }
}
</style>
