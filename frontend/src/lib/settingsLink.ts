// Links into the Settings dialog (lib/settings.ts). `settingsTo('integrations')` keeps the screen that is open and adds
// `?settings=integrations`, so the dialog opens over it (an event type being edited stays as it is behind the dialog).
// `settingsClosed()` is the same address without the dialog. Both read the router's current route, so a template
// that calls them follows the route.
import type { LocationQueryRaw, RouteLocationRaw } from 'vue-router'
import { router } from '@/router.host'
import type { SettingsKey } from './settings'

export function settingsTo(key: SettingsKey, query: LocationQueryRaw = {}): RouteLocationRaw {
  const r = router.currentRoute.value
  // Another section's own filters (the Activity log's status) do not follow into the next section.
  const { status: _status, ...keep } = r.query
  return { path: r.path, query: { ...keep, ...query, settings: key } }
}

export function settingsClosed(): RouteLocationRaw {
  const r = router.currentRoute.value
  const { settings: _s, status: _status, gmail: _g, oauth: _o, ...keep } = r.query
  return { path: r.path, query: keep }
}
