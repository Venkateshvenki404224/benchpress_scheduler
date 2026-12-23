import { createApp } from 'vue'
import App from './App.vue'
import { dirOf } from './components/ui/UiProvider.vue'
import { schedFetcher } from './api'
import { boot } from './boot'
import { installI18n } from './i18n'
import { installNetworkObserver } from './net'
import { installBranding } from './stores/branding'
import { installPwa } from './stores/pwa'
import { plainText, toast } from './lib/toast'
import './style.css'

// The page language: what the server says (boot.lang).
const lang = boot.lang || 'en'
document.documentElement.lang = lang
document.documentElement.dir = dirOf(lang)

// Tenant colours (light + dark), favicon and theme from the branding record before anything renders.
installBranding()

// Offline banner, session-expiry redirect and the 403 toast.
installNetworkObserver()

// Remember the browser's install offer (host app only: the booking pages are not installable).
if (boot.kind === 'host') installPwa()

// The guest page never downloads host screens, and the host app never downloads the booking pages.
async function start() {
  // frappe-ui is the host app's data layer only (createResource); the guest closure never loads it (plan 40 D-11).
  const [{ router }] = await Promise.all([
    boot.kind === 'guest' ? import('./router.guest') : boot.kind === 'auth' ? import('./router.auth') : import('./router.host'),
    boot.kind === 'host' ? configureFrappeUi() : undefined,
  ])
  const app = createApp(App).use(router)
  installI18n(app)
  await router.isReady()
  app.mount('#app')
}

// One fetcher for every frappe-ui resource: it keeps the error body (ApiError {status, code, data}) and sends
// X-Frappe-CSRF-Token only when window.csrf_token exists. msgprint() messages on a successful call are shown as
// toasts (plain text).
async function configureFrappeUi() {
  const { setConfig } = await import('frappe-ui')
  setConfig('resourceFetcher', schedFetcher)
  setConfig('serverMessagesHandler', (messages: string[]) => {
    for (const m of messages) {
      let text = m
      try {
        text = JSON.parse(m).message ?? m
      } catch {
        // plain string
      }
      const plain = plainText(String(text || ''))
      if (plain) toast.info(plain)
    }
  })
}

start()
