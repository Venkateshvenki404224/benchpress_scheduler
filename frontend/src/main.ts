import { createApp } from 'vue'
import { setConfig } from 'frappe-ui'
import App from './App.vue'
import { schedFetcher } from './api'
import { boot } from './boot'
import { installI18n } from './i18n'
import { installNetworkObserver } from './net'
import { installBranding } from './stores/branding'
import { installPwa } from './stores/pwa'
import { plainText, toast } from './lib/toast'
import './style.css'

// Tenant colours (light + dark), favicon and theme from the branding record before anything renders.
installBranding()

// Offline banner, session-expiry redirect and the 403 toast.
installNetworkObserver()

// Remember the browser's install offer (host app only: the booking pages are not installable).
if (boot.kind === 'host') installPwa()

// One fetcher for every frappe-ui resource: it keeps the error body (ApiError {status, code, data}) and sends
// X-Frappe-CSRF-Token only when window.csrf_token exists (a Guest has none).
setConfig('resourceFetcher', schedFetcher)

// msgprint() messages on a successful call are shown as toasts (plain text).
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

// The guest page never downloads host screens, and the host app never downloads the booking pages.
async function start() {
  const { router } = boot.kind === 'guest' ? await import('./router.guest') : await import('./router.host')
  const app = createApp(App).use(router)
  installI18n(app)
  await router.isReady()
  app.mount('#app')
}
start()
