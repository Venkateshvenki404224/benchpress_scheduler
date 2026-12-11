// Sidebar entries (44-ux-spec.md section 2.1). Hidden items are a convenience only: the server refuses anyway.
// Labels are translated where they are shown (the shell calls __(label)); the strings here are the source texts.
// Order: the host's own screens first, then the "Workspace admin" group, which only admins see.
// Settings, Integrations, People, Branding and Workspace are not here: they open in the Settings dialog from the user
// menu, under the person's name (owner, 11 Dec 2026; lib/settings.ts). The admin group is empty for now and kept for
// any admin screen that is not a setting.
export interface NavItem {
  section: string
  label: string
  path: string
  icon: string
  /** Only workspace admins see it (the "Workspace admin" group). */
  admin?: boolean
}

export const NAV: NavItem[] = [
  { section: 'dashboard', label: 'Dashboard', path: '/', icon: 'lucide-layout-dashboard' },
  { section: 'event-types', label: 'Event types', path: '/event-types', icon: 'lucide-calendar-plus' },
  { section: 'bookings', label: 'Bookings', path: '/bookings', icon: 'lucide-calendar-check' },
  { section: 'availability', label: 'Availability', path: '/availability', icon: 'lucide-clock' },
  { section: 'teams', label: 'Teams', path: '/teams', icon: 'lucide-users' },
  { section: 'reports', label: 'Reports', path: '/reports', icon: 'lucide-chart-column' },
]

/** The two groups of the sidebar: the host's screens, then the admin group (empty for a host). */
export function navGroups(admin: boolean): { main: NavItem[]; admin: NavItem[] } {
  return { main: NAV.filter((n) => !n.admin), admin: admin ? NAV.filter((n) => n.admin) : [] }
}
