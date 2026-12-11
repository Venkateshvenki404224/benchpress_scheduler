// Event type form model (plan 40 §2.3 field names). One place for: the shape the editor edits, normalising what the
// server sends (a few stub field names differ from the DocType), the payload sent back, client-side validation and the
// field -> tab map used to mark tabs that hold an error. No Vue here, so it is unit-tested directly.
import { __ } from '@/i18n'
// Every pickable colour lives in one data file (plan 40 §2.4, D-19); the editor and lib/templates.ts read it by key.
import swatchData from '../../../../../benchpress_scheduler/design/swatches.json'

export type Kind = 'One-on-one' | 'Group' | 'Collective' | 'Round robin'
export type LocationType = 'Jitsi' | 'Custom link' | 'Phone' | 'In person' | 'Google Meet' | 'Zoho Meeting'
export type QuestionType = 'short text' | 'long text' | 'email' | 'phone' | 'dropdown' | 'radio' | 'checkboxes' | 'checkbox'
export type TabKey = 'details' | 'limits' | 'location' | 'questions' | 'team' | 'share'

export interface QuestionRow {
  key: string
  label: string
  type: QuestionType
  required: boolean
  /** One option per line (the DocType stores a Small Text). */
  options: string
  /** True until saved: only then does the key follow the label. */
  isNew?: boolean
}
export interface EventHostRow {
  host: string
  display_name: string
  role: 'Fixed' | 'Rotating'
  priority: 'High' | 'Medium' | 'Low'
  weight: number
}
export interface ReminderRow {
  minutes_before: number
  recipient: 'Invitee' | 'Host' | 'Both'
}

export interface EventTypeForm {
  name: string
  owner_kind: 'Host' | 'Team'
  team: string
  title: string
  slug: string
  /** Client only, never sent. True while the link address is the one derived from the title (a new event type, the
   * host has not typed in the link field). toPayload then leaves `slug` out, so the server picks a free one and a
   * repeated title gets "-2" instead of an error (30 G9). The editor sets it for a new form; editing the field clears it. */
  slug_auto: boolean
  description: string
  kind: Kind
  duration_minutes: number
  color: string
  is_active: boolean
  is_secret: boolean
  requires_confirmation: boolean
  schedule: string
  buffer_before_min: number
  buffer_after_min: number
  min_notice_minutes: number
  window_days: number
  max_per_day: number
  max_per_week: number
  per_email_active_cap: number
  seats: number
  show_seats_left: boolean
  location_type: LocationType
  location_value: string
  fallback_location: 'None' | 'Jitsi'
  hosts: EventHostRow[]
  questions: QuestionRow[]
  reminders: ReminderRow[]
  // read-only, from the server
  route_key: string
  url: string
  owner_label: string
}

export const KINDS: Kind[] = ['One-on-one', 'Round robin', 'Collective', 'Group']
export const TEAM_KINDS: Kind[] = ['Round robin', 'Collective']
export const QUESTION_TYPES: QuestionType[] = ['short text', 'long text', 'email', 'phone', 'dropdown', 'radio', 'checkboxes', 'checkbox']
export const CHOICE_TYPES: QuestionType[] = ['dropdown', 'radio', 'checkboxes']
export const SLUG_RE = /^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$/
export const HEX_RE = /^#[0-9a-fA-F]{6}$/
/** Event type colours, from design/swatches.json `event_type`. Labels are English source strings: show them via __(). */
export const SWATCHES: { key: string; value: string; label: string }[] = swatchData.event_type.map((s) => ({ key: s.key, value: s.value.toUpperCase(), label: s.label }))

/** An event type colour by its swatches.json key ('indigo', 'teal' ...). An unknown key falls back to the first swatch. */
export function swatch(key: string): string {
  return (SWATCHES.find((s) => s.key === key) || SWATCHES[0]).value
}

export function blankForm(): EventTypeForm {
  return {
    name: '',
    owner_kind: 'Host',
    team: '',
    title: '',
    slug: '',
    slug_auto: false,
    description: '',
    kind: 'One-on-one',
    duration_minutes: 30,
    color: swatch('indigo'),
    is_active: true,
    is_secret: false,
    requires_confirmation: false,
    schedule: '',
    buffer_before_min: 0,
    buffer_after_min: 0,
    min_notice_minutes: 60,
    window_days: 30,
    max_per_day: 0,
    max_per_week: 0,
    per_email_active_cap: 3,
    seats: 10,
    show_seats_left: false,
    location_type: 'Jitsi',
    location_value: '',
    fallback_location: 'None',
    hosts: [],
    questions: [],
    reminders: [],
    route_key: '',
    url: '',
    owner_label: '',
  }
}

export function slugify(text: string, max = 50): string {
  return (text || '')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, max)
    .replace(/-+$/g, '')
}

/** A question key from its label: lower snake case, unique among `taken`. Never "name" or "email" (always asked). */
export function questionKey(label: string, taken: string[]): string {
  let base = (label || 'question')
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .slice(0, 40)
  if (!base || base === 'name' || base === 'email') base = 'q_' + (base || 'question')
  let key = base
  let i = 2
  while (taken.includes(key)) key = `${base}_${i++}`
  return key
}

const num = (v: any, d: number) => {
  const n = typeof v === 'string' && v.trim() === '' ? NaN : Number(v)
  return Number.isFinite(n) ? n : d
}
const flag = (v: any) => v === true || v === 1 || v === '1'

const QTYPE_ALIAS: Record<string, QuestionType> = {
  text: 'short text',
  'small text': 'long text',
  textarea: 'long text',
  select: 'dropdown',
  'yes or no': 'checkbox',
}
function qtype(v: any): QuestionType {
  const s = String(v || '').toLowerCase()
  if ((QUESTION_TYPES as string[]).includes(s)) return s as QuestionType
  return QTYPE_ALIAS[s] || 'short text'
}

/** Turn a server record into the editable form. Unknown keys are dropped, missing ones take the blank default. */
export function fromServer(rec: Record<string, any> | null | undefined): EventTypeForm {
  const r = rec || {}
  const b = blankForm()
  const pick = (...keys: string[]) => keys.map((k) => r[k]).find((v) => v !== undefined && v !== null)
  const options = (v: any) => (Array.isArray(v) ? v.join('\n') : String(v ?? ''))
  return {
    ...b,
    name: String(r.name || ''),
    owner_kind: r.owner_kind === 'Team' || r.team ? 'Team' : 'Host',
    team: String(r.team || ''),
    title: String(r.title || ''),
    slug: String(r.slug || ''),
    slug_auto: false,
    description: String(r.description || ''),
    kind: (KINDS as string[]).includes(r.kind) ? r.kind : b.kind,
    duration_minutes: num(r.duration_minutes, b.duration_minutes),
    color: HEX_RE.test(r.color || '') ? String(r.color).toUpperCase() : b.color,
    is_active: r.is_active === undefined ? true : flag(r.is_active),
    is_secret: flag(r.is_secret),
    requires_confirmation: flag(r.requires_confirmation),
    schedule: String(r.schedule || ''),
    buffer_before_min: num(pick('buffer_before_min', 'buffer_before_minutes'), 0),
    buffer_after_min: num(pick('buffer_after_min', 'buffer_after_minutes'), 0),
    min_notice_minutes: num(pick('min_notice_minutes', 'minimum_notice_minutes'), b.min_notice_minutes),
    window_days: num(pick('window_days', 'max_days_ahead'), b.window_days),
    max_per_day: num(pick('max_per_day', 'daily_limit'), 0),
    max_per_week: num(pick('max_per_week', 'weekly_limit'), 0),
    per_email_active_cap: num(r.per_email_active_cap, b.per_email_active_cap),
    seats: num(r.seats, b.seats),
    show_seats_left: flag(r.show_seats_left),
    location_type: r.location_type || b.location_type,
    location_value: String(pick('location_value', 'location_text') ?? ''),
    fallback_location: r.fallback_location === 'Jitsi' ? 'Jitsi' : 'None',
    hosts: (r.hosts || []).map((h: any) => ({
      host: String(h.host || ''),
      display_name: String(h.display_name || h.host_name || h.host || ''),
      role: h.role === 'Fixed' ? 'Fixed' : 'Rotating',
      priority: ['High', 'Medium', 'Low'].includes(h.priority) ? h.priority : 'Medium',
      weight: num(h.weight, 100),
    })),
    questions: (r.questions || []).map((q: any) => ({
      key: String(q.key || ''),
      label: String(q.label || ''),
      type: qtype(q.type),
      required: flag(q.required),
      options: options(q.options),
    })),
    reminders: (r.reminders || []).map((m: any) => ({
      minutes_before: num(m.minutes_before, 60),
      recipient: ['Invitee', 'Host', 'Both'].includes(m.recipient) ? m.recipient : 'Invitee',
    })),
    route_key: String(r.route_key || ''),
    url: String(r.url || ''),
    owner_label: String(r.owner_label || ''),
  }
}

/** True when save_event_type gets the link address: always for a saved event type, and for a new one only when the
 * host edited the link field (30 G9). Otherwise the server derives a free one from the title. */
export const sendsSlug = (f: EventTypeForm): boolean => !!f.name || !f.slug_auto

/** What save_event_type receives (plan §2.3 names; checkboxes as 0/1; nothing display-only). */
export function toPayload(f: EventTypeForm): Record<string, any> {
  const team = f.owner_kind === 'Team'
  const out: Record<string, any> = {
    owner_kind: f.owner_kind,
    title: f.title.trim(),
    description: f.description.trim(),
    kind: f.kind,
    duration_minutes: Math.round(f.duration_minutes),
    color: f.color.toUpperCase(),
    is_active: f.is_active ? 1 : 0,
    is_secret: f.is_secret ? 1 : 0,
    requires_confirmation: f.requires_confirmation ? 1 : 0,
    schedule: team ? '' : f.schedule,
    buffer_before_min: f.buffer_before_min,
    buffer_after_min: f.buffer_after_min,
    min_notice_minutes: f.min_notice_minutes,
    window_days: f.window_days,
    max_per_day: f.max_per_day,
    max_per_week: f.max_per_week,
    per_email_active_cap: f.per_email_active_cap,
    seats: f.seats,
    show_seats_left: f.show_seats_left ? 1 : 0,
    location_type: f.location_type,
    location_value: needsValue(f.location_type) ? f.location_value.trim() : '',
    fallback_location: isProviderLocation(f.location_type) ? f.fallback_location : 'None',
    hosts: team ? f.hosts.map((h) => ({ host: h.host, role: h.role, priority: h.priority, weight: h.weight })) : [],
    questions: f.questions.map((q) => ({
      key: q.key,
      label: q.label.trim(),
      type: q.type,
      required: q.required ? 1 : 0,
      options: CHOICE_TYPES.includes(q.type) ? cleanOptions(q.options).join('\n') : '',
    })),
    reminders: f.reminders.map((m) => ({ minutes_before: m.minutes_before, recipient: m.recipient })),
  }
  if (sendsSlug(f)) out.slug = f.slug.trim()
  if (f.name) out.name = f.name
  if (team) out.team = f.team
  return out
}

export const needsValue = (t: LocationType) => t === 'Custom link' || t === 'Phone' || t === 'In person'
export const isProviderLocation = (t: LocationType) => t === 'Google Meet' || t === 'Zoho Meeting'
export const cleanOptions = (text: string) => text.split('\n').map((s) => s.trim()).filter(Boolean)

/** Which tab holds a field (for the error dot on a tab). */
export function tabOf(field: string): TabKey {
  if (['buffer_before_min', 'buffer_after_min', 'min_notice_minutes', 'window_days', 'max_per_day', 'max_per_week', 'per_email_active_cap', 'seats', 'show_seats_left', 'schedule'].includes(field)) return 'limits'
  if (['location_type', 'location_value', 'fallback_location'].includes(field)) return 'location'
  if (field === 'questions' || field.startsWith('questions.')) return 'questions'
  if (field === 'hosts' || field.startsWith('hosts.')) return 'team'
  return 'details'
}

export type FieldErrors = Record<string, string>

/** Checks the browser can do before asking the server. The server checks again. */
export function validate(f: EventTypeForm): FieldErrors {
  const e: FieldErrors = {}
  if (!f.title.trim()) e.title = __('Enter a title.')
  else if (f.title.length > 140) e.title = __('Use 140 characters or fewer.')
  // A derived link address is not sent (see sendsSlug), so it is not checked: the server makes a valid one.
  if (!sendsSlug(f)) {
    /* the server picks the link address */
  } else if (!f.slug.trim()) e.slug = __('Enter a link name.')
  else if (!SLUG_RE.test(f.slug)) e.slug = __('Use 3 to 50 letters, numbers and dashes. Start and end with a letter or number.')
  if (f.description.length > 4000) e.description = __('Use 4000 characters or fewer.')
  if (!Number.isInteger(f.duration_minutes) || f.duration_minutes < 5 || f.duration_minutes > 720) e.duration_minutes = __('Enter a whole number of minutes from 5 to 720.')
  if (!HEX_RE.test(f.color)) e.color = __('Enter a colour like #4361EE.')
  if (f.owner_kind === 'Team' && !f.team) e.team = __('Choose a team.')
  const int = (k: keyof EventTypeForm, min: number, max: number, msg: string) => {
    const v = f[k] as number
    if (!Number.isInteger(v) || v < min || v > max) e[k] = msg
  }
  int('buffer_before_min', 0, 120, __('Enter 0 to 120 minutes.'))
  int('buffer_after_min', 0, 120, __('Enter 0 to 120 minutes.'))
  int('min_notice_minutes', 0, 525600, __('Enter a time of 0 or more.'))
  int('window_days', 1, 730, __('Enter 1 to 730 days.'))
  int('max_per_day', 0, 1000, __('Enter 0 for no limit, or a number.'))
  int('max_per_week', 0, 5000, __('Enter 0 for no limit, or a number.'))
  int('per_email_active_cap', 1, 100, __('Enter 1 to 100.'))
  if (f.kind === 'Group') int('seats', 1, 500, __('Enter 1 to 500 seats.'))
  if (needsValue(f.location_type) && !f.location_value.trim()) {
    e.location_value =
      f.location_type === 'Custom link' ? __('Enter the meeting link.') : f.location_type === 'Phone' ? __('Enter a phone number or instructions.') : __('Enter the address.')
  } else if (f.location_type === 'Custom link' && !/^https?:\/\/\S+$/i.test(f.location_value.trim())) {
    e.location_value = __('Enter a link that starts with https://.')
  }
  const keys = new Set<string>()
  f.questions.forEach((q, i) => {
    if (!q.label.trim()) e[`questions.${i}.label`] = __('Enter the question.')
    if (keys.has(q.key)) e[`questions.${i}.label`] = __('Two questions have the same name. Change the wording.')
    keys.add(q.key)
    if (CHOICE_TYPES.includes(q.type) && cleanOptions(q.options).length < 1) e[`questions.${i}.options`] = __('Add at least one choice.')
  })
  if (f.owner_kind === 'Team' && TEAM_KINDS.includes(f.kind) && f.hosts.length === 0) e.hosts = __('Add at least one host.')
  f.hosts.forEach((h, i) => {
    if (!Number.isInteger(h.weight) || h.weight < 1 || h.weight > 1000) e[`hosts.${i}.weight`] = __('Enter 1 to 1000.')
  })
  return e
}

/** Map a server INVALID error ({message, data.fields: [name]}) onto fields: every named field shows the message. */
export function serverFieldErrors(error: any): FieldErrors {
  let fields: string[] = Array.isArray(error?.data?.fields) ? error.data.fields : []
  const msg = (Array.isArray(error?.messages) && error.messages[0]) || error?.message || __('Check this field.')
  // The doctype's plain validation error ("You already have an event type with this slug.") names no field.
  if (!fields.length && /\bslug\b/i.test(String(msg))) fields = ['slug']
  const out: FieldErrors = {}
  for (const f of fields) out[f] = String(msg)
  return out
}

export function kindLabel(k: string): string {
  return { 'One-on-one': __('One-on-one'), 'Round robin': __('Round robin'), Collective: __('Collective'), Group: __('Group') }[k] || k
}

/** "/book/h/ana/intro" -> "/book/e/h/ana/intro" (the embed route without page chrome). */
export function embedPath(url: string): string {
  return url.replace(/^(\/book)\//, '$1/e/')
}
export function previewPath(url: string): string {
  return url + (url.includes('?') ? '&' : '?') + 'preview=1'
}

/** Teams the user may make event types for (host.list_teams `can_manage`: a team manager or an admin). A plain member
 * is refused by the server at Create, so those teams are not offered. */
export const ownableTeams = <T extends { can_manage?: boolean }>(teams: T[]): T[] => teams.filter((t) => t.can_manage !== false)
