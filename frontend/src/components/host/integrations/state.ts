// Integration card words (design notes 3.2, plan 3.5). The badge label comes ONLY from the server's `state`.
// "Connected" is printed for state `connected` and nowhere else (G15): do not write that word in any other string.
import { __ } from '@/i18n'

export interface CardCalendar {
  id: string
  name: string
  check_conflicts: number | boolean
  is_destination: number | boolean
}
export interface Card {
  provider: string
  parts: string[]
  state: string
  account_label: string
  verified_at: string | null
  reason: string
  redirect_uris: string[]
  dc: string
  notes: string
  /** Workspace cards only: the saved client ID (a public identifier, never the secret). */
  client_id?: string
  /** Optional: 'host' for a personal connection, 'workspace' (default for an admin) for the shared one. */
  scope?: string
  /** Host cards of Google / Zoho Calendar: the calendars the connection knows. */
  calendars?: CardCalendar[]
}
export interface CrmSettings {
  crm_record_type: string
  crm_lead_source: string
  crm_trigger_workflows: number | boolean
  crm_cancel_action: string
}
export const CRM_DEFAULTS: CrmSettings = { crm_record_type: 'Lead', crm_lead_source: 'Benchpress Scheduler', crm_trigger_workflows: 0, crm_cancel_action: 'Mark cancelled' }

export interface MailState {
  state: string
  line: string
  address?: string
}

export const PROVIDER_NAME: Record<string, string> = { google: 'Google', zoho: 'Zoho', jitsi: 'Jitsi', webhooks: 'Webhooks' }
export const PART_LABEL: Record<string, string> = {
  calendar: 'Calendar',
  meet: 'Meet',
  mail: 'Gmail',
  crm: 'CRM',
  meeting: 'Meeting',
  webhooks: 'Webhooks',
}

export type Tone = 'neutral' | 'success' | 'warning' | 'danger'

/** Badge label and tone for a state. The label table is closed: an unknown state gets a neutral "Unknown". */
export function badgeOf(state: string): { label: string; tone: Tone } {
  switch (state) {
    case 'not_configured':
      return { label: __('Not configured'), tone: 'neutral' }
    case 'not_connected':
      return { label: __('Not connected'), tone: 'neutral' }
    case 'connected':
      return { label: __('Connected'), tone: 'success' }
    case 'needs_reauth':
      return { label: __('Sign in again'), tone: 'warning' }
    case 'error':
      return { label: __('Problem'), tone: 'danger' }
    case 'ready':
      return { label: __('Ready'), tone: 'success' }
    default:
      return { label: __('Unknown'), tone: 'neutral' }
  }
}

export function relativeTime(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return ''
  const t = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso.replace(' ', 'T') + 'Z')
  if (Number.isNaN(t)) return ''
  const s = Math.round((t - now) / 1000)
  const rtf = new Intl.RelativeTimeFormat(document.documentElement.lang || undefined, { numeric: 'auto' })
  const abs = Math.abs(s)
  if (abs < 60) return rtf.format(0, 'second')
  if (abs < 3600) return rtf.format(Math.round(s / 60), 'minute')
  if (abs < 86400) return rtf.format(Math.round(s / 3600), 'hour')
  return rtf.format(Math.round(s / 86400), 'day')
}

/** The line under the card title (design notes 3.2). */
export function lineOf(card: Card, isAdmin: boolean): string {
  const name = PROVIDER_NAME[card.provider] || card.provider
  switch (card.state) {
    case 'not_configured':
      return isAdmin ? __('Add the client ID and secret to switch this on.') : __('Not set up for this workspace yet.')
    case 'not_connected':
      return isAdmin ? __('Keys are saved. Sign in to link your account.') : __('Sign in to link your account.')
    case 'connected': {
      const when = relativeTime(card.verified_at)
      return [card.account_label, when ? __('Checked {0}.', [when]) : ''].filter(Boolean).join('. ').replace(/\.\./g, '.')
    }
    case 'needs_reauth':
      return __('{0} no longer accepts the saved sign-in. Sign in again to continue.', [name])
    case 'error':
      return __('The last check failed: {0}.', [card.reason || __('no reason given')])
    case 'ready':
      return __('No setup needed.')
    default:
      return ''
  }
}

/** The workspace Google / Zoho card as a Scheduler Admin (the client's admin, not a System Manager) sees it: the
 * keys are entered by a System Manager, so a missing key reads "Not configured" with the note of ux spec 44 section
 * 3.6 (and "Copy request" on the card); once the keys are in, Not connected or Connected. Never the keys themselves.
 * Benchpress staff (System Manager) see badgeOf and lineOf with the key dialog. */
export function plainBadge(card: Card): { label: string; tone: Tone } {
  return badgeOf(card.state)
}
/** Kept for reference: the 0.2 line on a plain card before the keys were in (replaced by ADMIN_KEYS_NOTE, T-35). */
export const ONBOARDING_LINE = 'Benchpress connects this with you during onboarding.'
export function plainLine(card: Card): string {
  if (card.state === 'not_configured') return __(ADMIN_KEYS_NOTE)
  if (card.state === 'not_connected')
    return card.provider === 'google' ? __('Each host connects their own Google account on this page.') : connectLine(card)
  return lineOf(card, false)
}

// Admin first (ux spec 44 sections 3.5 and 3.6; plan 40 D-06, D-30). No sentence here names a person: "who" is a role.
/** The Google or Zoho card of a Scheduler Admin who is not a System Manager, keys missing. */
export const ADMIN_KEYS_NOTE = 'A System Manager adds these keys (Benchpress support on a hosted site). Until then hosts see Not configured.'
/** The key dialog's description. */
export const KEYS_DIALOG_NOTE = 'A System Manager enters these keys once for the whole workspace. Hosts then connect their own calendars.'
/** What "Copy request" puts on the clipboard (the step 2 message of ux spec 44 section 3.2); {0} is the site address. */
export const KEYS_REQUEST =
  'Our Benchpress Scheduler workspace at {0} needs Google or Zoho keys so hosts can connect their calendars. Add the client ID and secret on the Integrations page of Benchpress Scheduler. That page lists the redirect addresses to register with the provider.'

/** A host's Google or Zoho card while the keys are missing: the three lines of ux spec 44 section 3.5. */
export function waitingLines(provider: string): { label: string; line: string; ask: string } {
  const label = __('Waiting for your admin')
  if (provider === 'zoho')
    return {
      label,
      line: __('Waiting for a Scheduler admin in your workspace to add the Zoho keys.'),
      ask: __('What to ask for: the Zoho keys, so you can connect your Zoho calendar.'),
    }
  return {
    label,
    line: __('Waiting for a Scheduler admin in your workspace to add the Google keys.'),
    ask: __('What to ask for: the Google keys, so you can connect your Google calendar.'),
  }
}

/** The line on a card whose keys are saved and the person has not signed in yet (T4: the next page is the provider's). */
export function connectLine(card: Card): string {
  return __("You sign in on {0}'s page, then come back here.", [PROVIDER_NAME[card.provider] || card.provider])
}

export const ZOHO_NOTE = 'Not yet verified live with a real Zoho account. Outside .com, the Calendar and Meeting addresses are also unconfirmed.'
export const ZOHO_DCS = [
  { value: 'com', label: '.com (United States)' },
  { value: 'in', label: '.in (India)' },
  { value: 'eu', label: '.eu (Europe)' },
]
export const WEBHOOK_EVENTS = [
  { value: 'booking.created', label: 'Booking created' },
  { value: 'booking.rescheduled', label: 'Booking rescheduled' },
  { value: 'booking.cancelled', label: 'Booking cancelled' },
]
