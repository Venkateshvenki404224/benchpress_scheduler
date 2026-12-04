// Watches every /api/ request the SPA makes (everything goes through window.fetch) and applies the shell rules:
// - two network-level failures in a row (TypeError, 502, 503, 504) -> offline banner; 403, 409, 417, 429 never count;
// - a 403 because the session expired (user_id cookie is Guest, or session_expired in the body) -> full page load of
//   /login?redirect-to=<current path> (host shell only: a guest on /book is never sent to login);
// - any other 403 on the host shell -> danger toast "Not allowed for your role."; the user stays where they are.
// It only observes: requests and responses are passed through unchanged.
import { toast } from '@/lib/toast'
import { __ } from '@/i18n'
import { boot } from './boot'
import { installConnectionListeners, reportNetworkFailure, reportNetworkSuccess, setRawFetch } from './stores/ui'
import { redirectToLogin } from './stores/session'

let lastToast = 0

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === 'string') return input
  if (input instanceof URL) return input.href
  return (input as Request).url
}

function cookieUser(): string | null {
  const row = document.cookie.split('; ').find((c) => c.startsWith('user_id='))
  return row ? decodeURIComponent(row.slice(8)) : null
}

async function on403(res: Response) {
  if (boot.kind !== 'host') return // the booking pages answer their own errors
  let expired = false
  try {
    const body = await res.clone().json()
    expired = !!body?.session_expired
  } catch {
    // not JSON
  }
  const who = cookieUser()
  if (expired || !who || who === 'Guest') {
    redirectToLogin()
    return
  }
  const now = Date.now()
  if (now - lastToast > 1500) {
    lastToast = now
    toast.error(__('Not allowed for your role.'))
  }
}

export function installNetworkObserver() {
  const raw = window.fetch.bind(window)
  setRawFetch(raw)
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = urlOf(input)
    const isApi = url.includes('/api/')
    let res: Response
    try {
      res = await raw(input, init)
    } catch (err: any) {
      if (isApi && err?.name !== 'AbortError') reportNetworkFailure()
      throw err
    }
    if (isApi) {
      if (res.status === 502 || res.status === 503 || res.status === 504) {
        reportNetworkFailure()
      } else {
        reportNetworkSuccess()
        if (res.status === 403 && !url.includes('/api/method/logout')) on403(res)
      }
    }
    return res
  }
  installConnectionListeners()
}
