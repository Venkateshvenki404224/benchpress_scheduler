// Session store: user, roles, host profile, demo flags and logout. Server data is NOT kept here: screens use
// frappe-ui createResource or api.ts.
import { reactive } from 'vue'
import { __ } from '@/i18n'
import { boot } from '../boot'

const roleSet = new Set(boot.roles)

function cookie(name: string): string | null {
  const row = document.cookie.split('; ').find((c) => c.startsWith(name + '='))
  return row ? decodeURIComponent(row.slice(name.length + 1)) : null
}

export const session = reactive({
  user: boot.user,
  fullName: boot.full_name || boot.user,
  image: boot.image || '',
  roles: boot.roles,
  isAdmin: boot.is_admin,
  /** The signed-in user's host profile ({slug, display_name, timezone, time_format}) or null. */
  host: boot.host,
  settings: boot.settings,
  demoMode: !!boot.demo_mode,
  demoAllowed: !!boot.demo_allowed,
  loggingOut: false,
})

/** True while Frappe's user_id cookie says a user is signed in. */
export function isLoggedIn(): boolean {
  const user = cookie('user_id')
  return !!session.user && session.user !== 'Guest' && !!user && user !== 'Guest'
}

export function hasAnyRole(roles: readonly string[] | undefined | null): boolean {
  if (!roles || roles.length === 0) return true
  return roles.some((r) => roleSet.has(r))
}

/** Workspace admin: Scheduler Admin or System Manager. A convenience for hiding links; the server checks again. */
export function isAdmin(): boolean {
  return session.isAdmin || roleSet.has('Scheduler Admin') || roleSet.has('System Manager')
}

export function isSystemManager(): boolean {
  return roleSet.has('System Manager') || session.user === 'Administrator'
}

/** Name of the user's main role, for the role chip. */
export function roleLabel(): string {
  return isAdmin() ? __('Admin') : __('Host')
}

/** The role in words for the user menu header (44-ux-spec.md section 2.1): Scheduler Admin, System Manager or
 *  Scheduler Host. */
export function roleName(): string {
  if (roleSet.has('Scheduler Admin')) return __('Scheduler Admin')
  if (isSystemManager()) return __('System Manager')
  if (isAdmin()) return __('Scheduler Admin')
  return __('Scheduler Host')
}

/** First word of the full name, for the user menu trigger. */
export function firstName(): string {
  return (session.fullName || '').trim().split(/\s+/)[0] || session.user
}

export function initials(name: string): string {
  const words = (name || '').split(/\s+/).filter(Boolean)
  return ((words[0]?.[0] || '') + (words.length > 1 ? words[words.length - 1][0] : '')).toUpperCase() || '?'
}

/** Log out: POST logout, clear sessionStorage, then a full page load of /login. */
export async function logout(): Promise<void> {
  if (session.loggingOut) return
  session.loggingOut = true
  try {
    await fetch('/api/method/logout', {
      method: 'POST',
      headers: window.csrf_token ? { 'X-Frappe-CSRF-Token': window.csrf_token } : {},
      credentials: 'same-origin',
    })
  } catch {
    // still leave
  } finally {
    try {
      sessionStorage.clear()
    } catch {
      // storage blocked: nothing to clear
    }
    window.location.href = '/login'
  }
}

/** Send the browser to login and come back to `path` (must be under /scheduler) afterwards. */
export function redirectToLogin(path?: string): void {
  let back = path || window.location.pathname + window.location.search
  if (back !== '/scheduler' && !back.startsWith('/scheduler/')) back = '/scheduler'
  window.location.href = '/login?' + new URLSearchParams({ 'redirect-to': back }).toString()
}
