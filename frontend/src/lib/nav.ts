// Sidebar entries (plan 40 §4.1 "Navigation"). Hidden items are a convenience only: the server refuses anyway.
// Labels are translated where they are shown (the shell calls __(label)); the strings here are the source texts.
export interface NavItem {
  section: string
  label: string
  path: string
  icon: string
  /** Only workspace admins see it. */
  admin?: boolean
}

export const NAV: NavItem[] = [
  { section: 'dashboard', label: 'Dashboard', path: '/', icon: 'lucide-layout-dashboard' },
  { section: 'event-types', label: 'Event types', path: '/event-types', icon: 'lucide-calendar-plus' },
  { section: 'bookings', label: 'Bookings', path: '/bookings', icon: 'lucide-calendar-check' },
  { section: 'reports', label: 'Reports', path: '/reports', icon: 'lucide-chart-column' },
  { section: 'availability', label: 'Availability', path: '/availability', icon: 'lucide-clock' },
  { section: 'teams', label: 'Teams', path: '/teams', icon: 'lucide-users' },
  { section: 'people', label: 'People', path: '/people', icon: 'lucide-user-cog', admin: true },
  { section: 'integrations', label: 'Integrations', path: '/integrations', icon: 'lucide-plug' },
  { section: 'settings', label: 'Settings', path: '/settings', icon: 'lucide-settings' },
  { section: 'branding', label: 'Branding', path: '/branding', icon: 'lucide-palette', admin: true },
  { section: 'workspace', label: 'Workspace', path: '/workspace', icon: 'lucide-building-2', admin: true },
]
