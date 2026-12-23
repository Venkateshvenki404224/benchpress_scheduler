// Sidebar entries (44-ux-spec.md section 2.1). Hidden items are a convenience only: the server refuses anyway.
// Labels are translated here, where they are defined: the page has its messages before this module loads.
// Order: the host's own screens first, then the "Workspace admin" group, which only admins see.
// Settings, Integrations, People, Branding and Workspace are not here: they open in the Settings dialog from the user
// menu, under the person's name (owner, 11 Dec 2026; lib/settings.ts). The admin group is empty for now and kept for
// any admin screen that is not a setting.
import { __ } from '@/i18n'

export interface NavItem {
  section: string
  label: string
  path: string
  icon: string
  /** Only workspace admins see it (the "Workspace admin" group). */
  admin?: boolean
  /** Only people who take bookings (with a host profile) see it: an admin without one has nothing there. */
  host?: boolean
}

export const NAV: NavItem[] = [
  { section: 'dashboard', label: __('Dashboard'), path: '/', icon: 'lucide-layout-dashboard' },
  { section: 'event-types', label: __('Event types'), path: '/event-types', icon: 'lucide-calendar-plus' },
  { section: 'bookings', label: __('Bookings'), path: '/bookings', icon: 'lucide-calendar-check' },
  { section: 'availability', label: __('Availability'), path: '/availability', icon: 'lucide-clock', host: true },
  { section: 'teams', label: __('Teams'), path: '/teams', icon: 'lucide-users' },
  { section: 'reports', label: __('Reports'), path: '/reports', icon: 'lucide-chart-column' },
]

/** The two groups of the sidebar: the host's screens, then the admin group (empty for a host). Screens for people who
 * take bookings (Availability) are left out for an admin without a host profile (owner, 12 Dec 2026). */
export function navGroups(admin: boolean, takesBookings = true): { main: NavItem[]; admin: NavItem[] } {
  const shown = (n: NavItem) => takesBookings || !n.host
  return { main: NAV.filter((n) => !n.admin && shown(n)), admin: admin ? NAV.filter((n) => n.admin && shown(n)) : [] }
}
