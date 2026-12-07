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

/** The workspace Google / Zoho card as a Scheduler Admin (the client's admin) sees it: Not connected or Connected,
 * never the keys. Benchpress staff (System Manager) see badgeOf and lineOf with the keys form. */
export function plainBadge(card: Card): { label: string; tone: Tone } {
  return card.state === 'not_configured' ? badgeOf('not_connected') : badgeOf(card.state)
}
export const ONBOARDING_LINE = 'Benchpress connects this with you during onboarding.'
export function plainLine(card: Card): string {
  if (card.state === 'not_configured') return __(ONBOARDING_LINE)
  if (card.state === 'not_connected')
    return card.provider === 'google' ? __('Each host connects their own Google account on this page.') : __('Sign in to link your Zoho account.')
  return lineOf(card, false)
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
