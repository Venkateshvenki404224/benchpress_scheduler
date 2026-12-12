// The sign-in journey (docs/login-override/README.md): calls to Frappe's own endpoints and the page's words for their
// answers. Nothing here is a new endpoint: /api/method/login, frappe.core.doctype.user.user.sign_up, reset_password,
// update_password, test_password_strength, frappe.www.login.send_login_link and the LDAP login method.
// Bodies are form-encoded (as Frappe's own login page sends them); answers are JSON. X-Frappe-CSRF-Token goes with
// the request only when the page has a token (a Guest has none: Frappe checks the header only when the session
// holds one, frappe/auth.py validate_csrf_token). Server text is never shown as it is: it is mapped to our words.
import { __ } from '@/i18n'

export interface AuthReply {
  status: number
  json: Record<string, any>
}

export async function frappeCall(method: string, data: Record<string, string>): Promise<AuthReply> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
  }
  if (window.csrf_token) headers['X-Frappe-CSRF-Token'] = window.csrf_token
  const res = await fetch('/api/method/' + method, {
    method: 'POST',
    credentials: 'same-origin',
    headers,
    body: new URLSearchParams(data),
  })
  let json: Record<string, any> = {}
  try {
    json = (await res.json()) || {}
  } catch {
    // not JSON (a proxy page): the status says enough
  }
  return { status: res.status, json }
}

/** The text of Frappe's first server message, tags removed; '' when there is none. Used to recognise a case only. */
export function serverText(json: Record<string, any> | null | undefined): string {
  try {
    const first = JSON.parse(json?._server_messages || '[]')[0]
    let text = first
    try {
      text = JSON.parse(first).message
    } catch {
      // a plain string
    }
    return String(text || '').replace(/<[^>]+>/g, '').trim()
  } catch {
    return typeof json?.message === 'string' ? json.message : ''
  }
}

export const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** The field check of an email field: '' (empty), then the format. */
export function checkEmail(value: unknown, emptyText: string): string | undefined {
  const v = String(value ?? '').trim()
  if (!v) return emptyText
  return EMAIL.test(v) ? undefined : __('Enter an email like name@company.com.')
}

export const OFFLINE = () => __('You are offline. Connect to the internet, then try again.')
export const UNREACHABLE = () => __('We could not reach the server. Try again.')
export const isOffline = () => typeof navigator !== 'undefined' && navigator.onLine === false

/** `value` as a path on this site (path, query, hash), or '' when it is empty or points to another site. */
export function sameSitePath(value: unknown, origin = window.location.origin): string {
  const s = String(value ?? '').trim()
  if (!s || /[\\\u0000-\u001f]/.test(s)) return ''
  let url: URL
  try {
    url = new URL(s, origin + '/')
  } catch {
    return ''
  }
  if (url.origin !== origin || url.pathname.startsWith('//')) return ''
  return url.pathname + url.search + url.hash
}

/** Open `to` (a full page load: the next page is another shell). One place, so tests can stand in for it. */
export function go(to: string): void {
  window.location.assign(to)
}

export const isSchedulerPath = (path: string) => /^\/scheduler(?:[/?#]|$)/.test(path)

/** Where a successful sign-in goes: Frappe's redirect_to, then the page's redirect-to, then the home page, then
 *  /scheduler. A person with no Scheduler role (home page /welcome) is never sent into /scheduler: that is the
 *  not-allowed page; /welcome says calmly what happens next. */
export function signInTarget(json: Record<string, any>, redirectTo: string, origin = window.location.origin): string {
  const home = sameSitePath(json.home_page, origin)
  let to = sameSitePath(json.redirect_to, origin) || sameSitePath(redirectTo, origin) || home || '/scheduler'
  if (home === '/welcome' && (isSchedulerPath(to) || to === '/')) to = '/welcome'
  return to
}

/** Where the set-password page goes after a new password is set (Frappe answers with an address). A /scheduler
 *  address goes through /welcome, which sends a Scheduler user straight on and shows the rest the calm page. */
export function afterPasswordTarget(message: unknown, origin = window.location.origin): string {
  const to = sameSitePath(message, origin) || '/welcome'
  if (isSchedulerPath(to) || to === '/') return '/welcome?redirect-to=' + encodeURIComponent(isSchedulerPath(to) ? to : '/scheduler')
  return to
}

/** The words for a sign-in that did not work (status and Frappe's message, recognised, never shown as is). */
export function loginErrorText(status: number, json: Record<string, any>): string {
  if (status === 429) return __('Too many tries. Wait a few minutes, then try again.')
  const text = serverText(json)
  if (/locked/i.test(text)) return __('Too many wrong tries. This account is locked for a short time. Wait, then try again.')
  if (/ip address/i.test(text)) return __('You cannot sign in from this network.')
  if (/at this time/i.test(text)) return __('You cannot sign in at this time of day.')
  if (/username and password is not allowed/i.test(text)) return __('Sign-in with a password is turned off on this workspace.')
  if (/session expired/i.test(text)) return __('The sign-in took too long. Sign in again.')
  if (/verification code/i.test(text)) return __('The code is not correct. Try again.')
  return __('The email or password is not correct.')
}

export type SignUpOutcome =
  | { kind: 'done'; text: string }
  | { kind: 'field'; text: string }
  | { kind: 'alert'; text: string }
  | { kind: 'closed' }

/** frappe.core.doctype.user.user.sign_up answers [code, text]; it throws "Sign Up is disabled" when sign-up is off. */
export function signUpOutcome(r: AuthReply): SignUpOutcome {
  if (r.status === 429) return { kind: 'alert', text: __('Too many new accounts right now. Try again in an hour.') }
  const m = r.json.message
  if (Array.isArray(m)) {
    const code = Number(m[0])
    if (code === 1) return { kind: 'done', text: __('Check your email. We sent you a link to set your password.') }
    if (code === 2)
      return { kind: 'done', text: __('Thanks. A Scheduler admin checks new accounts. You get an email when yours is ready.') }
    if (code === 0)
      return /disabled/i.test(String(m[1] || ''))
        ? { kind: 'field', text: __('This account is switched off. Ask a Scheduler admin in your workspace.') }
        : { kind: 'field', text: __('This email already has an account. Sign in, or reset your password.') }
  }
  if (/sign ?up is disabled/i.test(serverText(r.json))) return { kind: 'closed' }
  return { kind: 'alert', text: __('We could not create your account. Try again.') }
}

/** The two-factor step's words, from Frappe's `verification` object (method, setup, prompt). Ours, never Frappe's. */
export function otpPrompt(v: Record<string, any> | null | undefined): string {
  if (!v || !v.setup) return __('We could not send your code. Ask a Scheduler admin in your workspace for help.')
  const prompt = String(v.prompt || '')
  if (v.method === 'SMS') {
    const to = prompt.match(/sent to (\S+)/i)?.[1]
    return to ? __('We sent a code by text message to {0}. Enter it here.', [to]) : __('We sent you a code by text message. Enter it here.')
  }
  if (/instructions/i.test(prompt))
    return __('We sent you an email with the steps to set up your authenticator app. Follow them, then enter the code here. Keep this page open.')
  if (v.method === 'Email') return __('We sent a code to your email. Enter it here.')
  return __('Open your authenticator app and enter the code it shows.')
}

export type PasswordOutcome =
  | { kind: 'done'; to: string }
  | { kind: 'expired' }
  | { kind: 'field'; field: 'old_password' | 'new_password'; text: string }
  | { kind: 'alert'; text: string }

/** frappe.core.doctype.user.user.update_password: 200 with an address; 410 for a used or expired link; 401 for a
 *  wrong current password; a thrown policy error for a weak password. */
export function passwordOutcome(r: AuthReply, origin = window.location.origin): PasswordOutcome {
  if (r.status === 200 && typeof r.json.message === 'string') return { kind: 'done', to: afterPasswordTarget(r.json.message, origin) }
  if (r.status === 410) return { kind: 'expired' }
  if (r.status === 401) return { kind: 'field', field: 'old_password', text: __('Your current password is not correct.') }
  if (r.status === 429) return { kind: 'alert', text: __('Too many tries. Try again in an hour.') }
  if (/password/i.test(serverText(r.json)))
    return { kind: 'field', field: 'new_password', text: __('This password is too easy to guess. Make it longer, or add more words.') }
  return { kind: 'alert', text: __('We could not set your password. Try again.') }
}

/** Frappe's strength score (0 to 4) in a word. */
export function strengthWord(score: unknown): string {
  const n = Number(score)
  if (!Number.isFinite(n) || score === null || score === '') return ''
  return n <= 1 ? __('Weak') : n === 2 ? __('Fair') : n === 3 ? __('Good') : __('Strong')
}
