// The Settings dialog's sections (owner, 11 Dec 2026: Settings opens from the user menu as one large dialog with the
// sections down the side, like Frappe Helpdesk). The dialog is driven by the address: `?settings=<key>` on whatever
// screen is open, so the screen stays behind it, a refresh keeps it open and a link can open it. The old addresses
// (/settings, /integrations, /integrations/log, /people, /assignment-rules, /branding, /workspace) redirect here
// (router.host.ts).
// Labels are translated here, where they are defined. `admin` sections are for workspace admins only.
import { __ } from '@/i18n'

export type SettingsKey = 'profile' | 'workspace' | 'branding' | 'email' | 'people' | 'assignment-rules' | 'integrations' | 'activity-log' | 'system' | 'sign-in' | 'oauth-apps'

export interface SettingsSection {
  key: SettingsKey
  label: string
  icon: string
  admin?: boolean
  /** Benchpress staff (System Manager) only. */
  staff?: boolean
  /** The old address of the screen, which redirects to this section. */
  path: string
}

export interface SettingsGroup {
  key: string
  label: string
  /** Shown only to workspace admins. */
  admin?: boolean
  /** Shown only to Benchpress staff (System Manager). */
  staff?: boolean
  sections: SettingsSection[]
}

export const SETTINGS_GROUPS: SettingsGroup[] = [
  { key: 'account', label: __('Account'), sections: [{ key: 'profile', label: __('Profile'), icon: 'lucide-circle-user', path: '/settings' }] },
  {
    key: 'workspace-admin',
    label: __('Workspace admin'),
    admin: true,
    sections: [
      { key: 'workspace', label: __('Workspace'), icon: 'lucide-building-2', admin: true, path: '/workspace' },
      { key: 'branding', label: __('Branding'), icon: 'lucide-palette', admin: true, path: '/branding' },
      // The outgoing email account (owner, 12 Dec 2026: no Desk; every setting in the app).
      { key: 'email', label: __('Email'), icon: 'lucide-mail', admin: true, path: '/email-settings' },
      { key: 'people', label: __('People'), icon: 'lucide-user-cog', admin: true, path: '/people' },
      // Assignment rules (A-05, docs/assignment-rules/44-ux.md §1.1).
      { key: 'assignment-rules', label: __('Assignment rules'), icon: 'lucide-split', admin: true, path: '/assignment-rules' },
    ],
  },
  {
    key: 'integrations',
    label: __('Integrations'),
    sections: [
      { key: 'integrations', label: __('Calendars and apps'), icon: 'lucide-plug', path: '/integrations' },
      { key: 'activity-log', label: __('Activity log'), icon: 'lucide-list-checks', admin: true, path: '/integrations/log' },
    ],
  },
  // What only Desk offered before (owner, 12 Dec 2026: "move it, and only System Managers"): the bot check, the Jitsi
  // server, the request expiry and who is a Scheduler Admin.
  {
    key: 'site-administration',
    label: __('Site administration'),
    admin: true,
    staff: true,
    sections: [
      { key: 'system', label: __('System'), icon: 'lucide-shield-check', admin: true, staff: true, path: '/system' },
      // Sign-in settings, design Option C (docs/login-override/design/design.md §5; owner, 12 Dec 2026)
      { key: 'sign-in', label: __('Sign-in'), icon: 'lucide-log-in', admin: true, staff: true, path: '/sign-in-settings' },
      { key: 'oauth-apps', label: __('Sign-in for other apps'), icon: 'lucide-app-window', admin: true, staff: true, path: '/oauth-apps' },
    ],
  },
]

export const SETTINGS_SECTIONS: SettingsSection[] = SETTINGS_GROUPS.flatMap((g) => g.sections)

export function settingsSection(key: unknown): SettingsSection | undefined {
  return SETTINGS_SECTIONS.find((s) => s.key === key)
}

/** The groups a person sees: admins see the admin groups, Benchpress staff (System Manager) also the staff group;
 * everyone else only the sections that are neither. */
export function settingsGroups(admin: boolean, staff = false): SettingsGroup[] {
  return SETTINGS_GROUPS.filter((g) => (admin || !g.admin) && (staff || !g.staff))
    .map((g) => ({ ...g, sections: g.sections.filter((s) => (admin || !s.admin) && (staff || !s.staff)) }))
    .filter((g) => g.sections.length)
}
