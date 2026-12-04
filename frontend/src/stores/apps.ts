// The apps the signed-in user may open: the same list as the Desk apps screen (frappe.apps.get_apps), already
// filtered by each app's has_permission hook on the server. Used by the "Apps" section of the user menu.
import { reactive } from 'vue'

export interface AppEntry {
  name: string
  title: string
  logo: string
  route: string
}

export const apps = reactive<{ list: AppEntry[]; loaded: boolean }>({ list: [], loaded: false })

// Only same-site paths with a plain shape reach a link; a hook cannot smuggle in a script URL.
function safeRoute(route: unknown): string {
  const r = String(route || '')
  return /^\/[A-Za-z0-9_\-./]*$/.test(r) && !r.startsWith('//') ? r : ''
}
function safeLogo(logo: unknown): string {
  const l = String(logo || '')
  return /^\/(assets|files)\/[^\s"'<>\\]+$/.test(l) ? l : ''
}

let started = false
export async function loadApps(): Promise<void> {
  if (started) return
  started = true
  try {
    const res = await fetch('/api/method/frappe.apps.get_apps', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
    if (!res.ok) return
    const body = await res.json()
    const rows: any[] = Array.isArray(body?.message) ? body.message : []
    apps.list = rows
      .map((a) => ({ name: String(a?.name || ''), title: String(a?.title || a?.name || ''), logo: safeLogo(a?.logo), route: safeRoute(a?.route) }))
      .filter((a) => a.name && a.route)
  } catch {
    // no list: the menu simply has no Apps section
  } finally {
    apps.loaded = true
  }
}
