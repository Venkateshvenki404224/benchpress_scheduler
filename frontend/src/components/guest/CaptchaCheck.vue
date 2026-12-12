<script setup lang="ts">
// Optional Cloudflare Turnstile check on the booking form (owner fe2, T-31; SEC-04). Shown only when the workspace set
// its keys (get_public_page sends captcha_site_key). Cloudflare's script loads only then; without keys no outside
// script runs (plan 40 §8.1 rule 9, the one recorded exception). The widget is Cloudflare's own iframe; this file
// draws no control, only the error line ("Complete the check, then confirm again.", ux spec 44 §4.3).
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { BookingStore } from '@/stores/booking'

const props = defineProps<{ store: BookingStore; siteKey: string }>()
const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
const box = ref<HTMLElement | null>(null)
const failed = ref(false)
let widget: string | null = null

type Turnstile = {
  render: (el: HTMLElement, opts: Record<string, unknown>) => string
  reset: (id: string) => void
  remove: (id: string) => void
}
const api = () => (window as unknown as { turnstile?: Turnstile }).turnstile

let loading: Promise<void> | null = null
function loadScript(): Promise<void> {
  if (api()) return Promise.resolve()
  if (loading) return loading
  loading = new Promise((resolve, reject) => {
    const el = document.createElement('script')
    el.src = SCRIPT
    el.async = true
    el.onload = () => resolve()
    el.onerror = () => {
      loading = null
      reject(new Error('turnstile'))
    }
    document.head.appendChild(el)
  })
  return loading
}

onMounted(async () => {
  try {
    await loadScript()
  } catch {
    failed.value = true
    return
  }
  const t = api()
  if (!t || !box.value) return
  widget = t.render(box.value, {
    sitekey: props.siteKey,
    callback: (token: string) => (props.store.captcha = token),
    'expired-callback': () => (props.store.captcha = ''),
    'error-callback': () => (props.store.captcha = ''),
  })
})
// Each answer is good for one send: after a send the store clears it and the widget fetches a new one.
watch(
  () => props.store.captchaRound,
  () => {
    const t = api()
    if (t && widget) t.reset(widget)
  },
)
onBeforeUnmount(() => {
  const t = api()
  if (t && widget) t.remove(widget)
})
</script>

<template>
  <div data-field="captcha" data-testid="bf-captcha">
    <div ref="box"></div>
    <p v-if="failed" role="alert" class="mt-1 text-sm font-medium text-danger" data-testid="bf-captcha-error">
      <span class="visually-hidden">{{ __('Error:') }} </span>{{ __('The check did not load. Reload the page and try again.') }}
    </p>
    <p v-else-if="store.fieldErrors.captcha" role="alert" class="mt-1 text-sm font-medium text-danger" data-testid="bf-captcha-error">
      <span class="visually-hidden">{{ __('Error:') }} </span>{{ store.fieldErrors.captcha }}
    </p>
  </div>
</template>
