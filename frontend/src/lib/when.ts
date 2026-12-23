// Booking times for the host app: always the host's zone (profile, else the browser's), with the zone name.
// UTC is only the wire format. Used by BookingTable, BookingDrawer and ReschedulePicker.
import { __, pageLocale } from '@/i18n'
import { session } from '@/stores/session'
import { canonicalZone } from '@/lib/zones'

export function hostZone(): string {
  const tz = session.host?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
  try {
    new Intl.DateTimeFormat('en', { timeZone: tz })
    return canonicalZone(tz)
  } catch {
    return 'UTC'
  }
}

export const hour12 = () => (session.host?.time_format || session.settings?.time_format || '12h') !== '24h'

export function fmt(iso: string, opts: Intl.DateTimeFormatOptions, zone = hostZone()): string {
  const d = new Date(iso)
  if (isNaN(d.getTime())) return ''
  return new Intl.DateTimeFormat(pageLocale(), { timeZone: zone, hour12: hour12(), ...opts }).format(d)
}

/** '9:00 to 10:00 AM' (one meridiem when both ends share it), '09:00 to 10:00' in 24 h. No zone: show it once per list. */
export function timeRange(start: string, end: string): string {
  const o: Intl.DateTimeFormatOptions = { hour: 'numeric', minute: '2-digit' }
  const a = fmt(start, o)
  const b = fmt(end, o)
  if (hour12()) {
    const ma = a.match(/\s*([AaPp]\.?[Mm]\.?)\s*$/)
    const mb = b.match(/\s*([AaPp]\.?[Mm]\.?)\s*$/)
    if (ma && mb && ma[1] === mb[1]) return __('{0} to {1}', [a.slice(0, ma.index).trim(), b])
  }
  return __('{0} to {1}', [a, b])
}
/** The host's zone name once, for a list heading: 'India Standard Time (Asia/Kolkata)'. */
export const zoneLabel = () => {
  const z = hostZone()
  const long = new Intl.DateTimeFormat(pageLocale(), { timeZone: z, timeZoneName: 'long' }).formatToParts(new Date()).find((p) => p.type === 'timeZoneName')?.value
  return long && long !== z ? `${long} (${z})` : z
}

export interface SlotRow {
  uid: string
  status: string
  kind: string
  start: string
  end: string
  event_title: string
  invitee_name: string
  [k: string]: unknown
}
/** Group bookings share one row per slot: same Group event, same start and end, none Pending. `more` holds the others. */
export function groupBySlot<T extends SlotRow>(rows: T[]): (T & { more: T[] })[] {
  const out: (T & { more: T[] })[] = []
  const seen = new Map<string, T & { more: T[] }>()
  for (const r of rows) {
    const g = r.kind === 'Group' && r.status !== 'Pending'
    const key = g ? [r.event_title, r.start, r.end, r.status].join('|') : ''
    const hit = key ? seen.get(key) : undefined
    if (hit) hit.more.push(r)
    else {
      const row = { ...r, more: [] as T[] }
      out.push(row)
      if (key) seen.set(key, row)
    }
  }
  return out
}
export const dayLabel = (iso: string) => fmt(iso, { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' })
export const dayLong = (iso: string) => fmt(iso, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
export function zoneAbbr(iso: string): string {
  const locale = pageLocale()
  const d = new Date(iso)
  // Other languages do not all write the zone last.
  if (!locale || isNaN(d.getTime())) return fmt(iso, { timeZoneName: 'short' }).split(' ').pop() || ''
  const parts = new Intl.DateTimeFormat(locale, { timeZone: hostZone(), timeZoneName: 'short' }).formatToParts(d)
  return parts.find((p) => p.type === 'timeZoneName')?.value || ''
}
export const dateTime = (iso: string) => `${dayLabel(iso)}, ${fmt(iso, { hour: 'numeric', minute: '2-digit' })} ${zoneAbbr(iso)}`

/** 'YYYY-MM-DD' of an instant in the host's zone. */
export function localDay(iso: string, zone = hostZone()): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: zone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(iso))
}

export function statusTone(status: string): string {
  return (
    { Confirmed: 'success', Pending: 'warning', Cancelled: 'neutral', Declined: 'danger', Expired: 'neutral', Completed: 'info', 'No-show': 'attention' } as Record<string, string>
  )[status] || 'neutral'
}
