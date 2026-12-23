// State and rules of one public booking page (owner fe2, T-33). One store per page visit:
//   const bk = createBookingStore('h/demo-host1/intro-call', location.search)
//   await bk.init()
// What it guarantees (plan §10.3 T-33):
//  - one get_slots call per month (cached, concurrent asks share the call); changing the zone, the date or 12/24 h
//    never calls the server, because the server sends the month plus 14 hours on each side and every grouping
//    here is a pure function of the cached UTC instants and the chosen zone;
//  - the first free day is preselected;
//  - a retry after a dropped answer reuses the idempotency key (guest/lib/idempotency.ts); the key is scoped by
//    event, start and email, so changing any of them starts a new attempt;
//  - SLOT_TAKEN keeps every answer, refreshes the slots and tells the page to show 'That time was just taken'.
// The manage token lives in memory only (never storage, never logged).
import { computed, reactive } from 'vue'
import { api, ApiError } from '@/api'
import { __, pageLocale } from '@/i18n'
import { boot } from '@/boot'
import { canonicalZone } from '@/lib/zones'
import {
  clearAttemptKey,
  formatTime,
  getAttemptKey,
  groupByLocalDate,
  isValidTimeZone,
  localDate,
  parsePrefill,
  type Prefill,
  type Slot,
} from '@/guest/lib'

export interface Question {
  key: string
  label: string
  type: string
  required: boolean | number
  options: string[]
}
export interface EventInfo {
  title: string
  description?: string
  duration_minutes: number
  color?: string
  kind?: string
  location_type?: string
  questions: Question[]
  show_seats_left?: boolean
  requires_confirmation?: boolean
  first_month?: string
  last_month?: string
  noindex?: boolean
  /** Signed by the server when the page loads; sent back with the booking (SEC-04). */
  form_stamp?: string
  /** The server refuses a booking sooner than this after the page loaded, so the form waits that long. */
  min_fill_seconds?: number
  /** Cloudflare Turnstile site key when the workspace turned the bot check on, else ''. */
  captcha_site_key?: string
}
export interface Owner {
  name: string
  photo: string
  team: boolean
}
export interface PublicBooking {
  uid: string
  status: string
  event_title: string
  kind?: string
  color?: string
  start: string
  end: string
  duration_minutes: number
  invitee_tz: string
  hosts: { display_name: string; photo?: string }[]
  location_type?: string
  location_text?: string
  join_url?: string
  conference_state?: string
  seats_left?: number
  can_reschedule?: boolean
  can_cancel?: boolean
}
export interface Confirmation {
  booking: PublicBooking
  manageToken: string
  ics: string
  replayed: boolean
  email: string
}
export type PageState =
  | 'loading'
  | 'ready'
  | 'notfound'
  | 'error'
  | 'ratelimited'
  | 'outside'
  | 'toosoon'
  | 'emailcap'
  | 'slottaken'
export type Step = 'pick' | 'form'

export const MONTH_RE = /^\d{4}-(0[1-9]|1[0-2])$/

export function detectZone(): string {
  try {
    const z = Intl.DateTimeFormat().resolvedOptions().timeZone
    if (isValidTimeZone(z)) return canonicalZone(z)
  } catch {
    // no Intl zone
  }
  return 'UTC'
}

export function monthOf(iso: string): string {
  return iso.slice(0, 7)
}
export function addMonth(month: string, n: number): string {
  const [y, m] = month.split('-').map(Number)
  const d = new Date(Date.UTC(y, m - 1 + n, 1))
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}`
}
export function lastDayOf(month: string): string {
  const [y, m] = month.split('-').map(Number)
  return `${month}-${String(new Date(Date.UTC(y, m, 0)).getUTCDate()).padStart(2, '0')}`
}

/** 'Monday', 'monday', '1' or 1 to 0..6 (Sunday = 0). */
export function weekStartIndex(v: unknown): 0 | 1 | 2 | 3 | 4 | 5 | 6 {
  const names = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday']
  const s = String(v ?? '').trim().toLowerCase()
  const i = names.indexOf(s)
  if (i >= 0) return i as 0
  const n = Number(s)
  return Number.isInteger(n) && n >= 0 && n <= 6 ? (n as 0) : 1
}

/** True for a 24 hour clock; the boot value wins, else the visitor's locale. */
export function defaultHour12(): boolean {
  const f = String(boot.time_format ?? '').toLowerCase()
  if (f.includes('24')) return false
  if (f.includes('12')) return true
  try {
    return Intl.DateTimeFormat(undefined, { hour: 'numeric' }).resolvedOptions().hour12 !== false
  } catch {
    return true
  }
}

// Browsers list old IANA aliases (Asia/Calcutta); every screen shows the current name (lib/zones.ts).
export const zoneName = (tz: string): string => canonicalZone(tz).replace(/_/g, ' ')
/** The one zone text for every guest screen: 'Asia/Kolkata (GMT+5:30)'. */
export const zoneText = (tz: string, iso?: string): string => `${zoneName(tz)} (${zoneAbbr(tz, iso)})`

export function zoneAbbr(tz: string, iso?: string): string {
  try {
    const parts = new Intl.DateTimeFormat('en', { timeZone: tz, timeZoneName: 'short' }).formatToParts(
      iso ? new Date(iso) : new Date(),
    )
    return parts.find((p) => p.type === 'timeZoneName')?.value || tz
  } catch {
    return tz
  }
}

function questionAnswer(q: Question, v: unknown): string {
  if (Array.isArray(v)) return v.join(', ')
  return v === undefined || v === null ? '' : String(v)
}

export function createBookingStore(eventRef: string, search: string | URLSearchParams = '') {
  const s = reactive({
    eventRef,
    state: 'loading' as PageState,
    owner: null as Owner | null,
    event: null as EventInfo | null,
    tz: detectZone(),
    hour12: defaultHour12(),
    /** Visible month, YYYY-MM. */
    month: '',
    /** Selected day in the chosen zone, YYYY-MM-DD, or ''. */
    date: '',
    /** Selected slot (UTC instant), or ''. */
    start: '',
    step: 'pick' as Step,
    slots: {} as Record<string, Slot>,
    months: {} as Record<string, 'loading' | 'ok' | 'error'>,
    monthError: '' as '' | 'notfound' | 'ratelimited' | 'error',
    name: '',
    email: '',
    answers: {} as Record<string, unknown>,
    consent: false,
    website: '',
    /** Turnstile answer for this attempt ('' until the widget is solved). Single use: cleared after each send. */
    captcha: '',
    /** Bumped after each send that used a Turnstile answer, so the widget gets a fresh one. */
    captchaRound: 0,
    /** Date.now() when the page data (and its form stamp) arrived. */
    pageAt: 0,
    submitting: false,
    fieldErrors: {} as Record<string, string>,
    formError: '' as '' | 'ratelimited' | 'error' | 'offline',
    outside: { earliest: '', latest: '', notice: '' },
    confirmation: null as Confirmation | null,
    prefill: { answers: {} } as Prefill,
    /** ?preview=1 from the host app: the signed-in owner may see a type that is off. */
    preview: new URLSearchParams(typeof search === 'string' ? search : search.toString()).get('preview') === '1' ? 1 : 0,
  })
  const inflight = new Map<string, Promise<void>>()
  let initSeq = 0

  // ---- derived data (pure functions of cached UTC slots and the zone: no server call) ----
  const byDate = computed(() => groupByLocalDate(Object.values(s.slots), s.tz))
  const availableDays = computed(() => Object.keys(byDate.value))
  const daySlots = computed<Slot[]>(() => byDate.value[s.date] || [])
  const minDate = computed(() => (s.event?.first_month ? s.event.first_month + '-01' : undefined))
  const maxDate = computed(() => (s.event?.last_month ? lastDayOf(s.event.last_month) : undefined))
  const monthHasTimes = computed(() => availableDays.value.some((d) => monthOf(d) === s.month))
  const monthLoading = computed(() => s.months[s.month] === 'loading')
  const monthLoaded = computed(() => s.months[s.month] === 'ok')
  const selectedSlot = computed(() => (s.start ? s.slots[s.start] || null : null))

  function slotLabel(iso: string): string {
    return formatTime(iso, s.tz, s.hour12, pageLocale())
  }

  function inWindow(month: string): boolean {
    const e = s.event
    if (!MONTH_RE.test(month)) return false
    if (e?.first_month && month < e.first_month) return false
    if (e?.last_month && month > e.last_month) return false
    return true
  }

  // ---- slots ----
  async function loadMonth(month: string, force = false): Promise<void> {
    if (!inWindow(month)) return
    if (!force && s.months[month] === 'ok') return
    const pending = inflight.get(month)
    if (pending) return pending
    s.months[month] = 'loading'
    const p = (async () => {
      try {
        const res = await api.get<{ slots: Slot[] }>('public.get_slots', {
          event_ref: s.eventRef,
          month,
          ...(s.preview ? { preview: 1 } : {}),
        })
        for (const sl of res?.slots || []) {
          if (sl && typeof sl.start === 'string') s.slots[sl.start] = { start: sl.start, seats_left: sl.seats_left }
        }
        s.months[month] = 'ok'
        s.monthError = ''
      } catch (e) {
        s.months[month] = 'error'
        const st = (e as ApiError).status
        s.monthError = st === 404 ? 'notfound' : st === 429 ? 'ratelimited' : 'error'
      } finally {
        inflight.delete(month)
      }
    })()
    inflight.set(month, p)
    return p
  }

  /** Drop every cached slot of the loaded months and fetch the visible month again (after SLOT_TAKEN). */
  async function refreshSlots(): Promise<void> {
    const loaded = Object.keys(s.months).filter((m) => s.months[m] === 'ok')
    s.slots = {}
    await Promise.all(loaded.map((m) => loadMonth(m, true)))
  }

  function firstDay(month?: string): string {
    const days = availableDays.value.filter((d) => !month || monthOf(d) === month)
    return days[0] || ''
  }

  /** Visible month changed (calendar arrows): load it; keep the selected day. */
  async function setMonth(month: string): Promise<void> {
    if (!inWindow(month) || month === s.month) return
    s.month = month
    await loadMonth(month)
  }

  function selectDate(date: string | null) {
    if (!date) return
    s.date = date
    if (s.start && localDate(s.start, s.tz) !== date) s.start = ''
  }

  function setZone(tz: string) {
    if (!isValidTimeZone(tz)) return
    tz = canonicalZone(tz)
    if (tz === s.tz) return
    s.tz = tz
    // A zone change can move slots to other dates: keep the chosen slot, follow it to its new date; else keep the
    // date when it still has times, else the first free day.
    if (s.start && s.slots[s.start]) s.date = localDate(s.start, tz)
    else if (!byDate.value[s.date]) s.date = firstDay(s.month) || firstDay()
  }

  function setHour12(v: boolean) {
    s.hour12 = v
  }

  /** Find the first month with a free day, starting at `from` (one call per month, stops at the window end). */
  async function findFirstFreeDay(from: string): Promise<boolean> {
    let m = from
    for (let guard = 0; guard < 14 && inWindow(m); guard++) {
      s.month = m
      await loadMonth(m)
      if (s.months[m] === 'error') return false
      const d = firstDay(m)
      if (d) {
        s.date = d
        return true
      }
      m = addMonth(m, 1)
    }
    s.month = from
    return false
  }

  async function init(): Promise<void> {
    const mine = ++initSeq
    s.state = 'loading'
    // P-08: ask for the slots while the page details are still on their way, instead of one call after the other.
    // The month is the one the page will almost always start on (a prefilled month, else this month); the call is
    // shared with `loadMonth(start)` below. When the page starts on another month (the notice period runs past
    // the end of this month) this one call was not needed, and nothing else changes.
    const early = parsePrefill(search, []).month || new Date().toISOString().slice(0, 7)
    const pageCall = api.get<any>('public.get_public_page', { event_ref: s.eventRef, preview: s.preview })
    if (MONTH_RE.test(early)) void loadMonth(early)
    try {
      const page = await pageCall
      if (mine !== initSeq) return
      const ev = page?.event
      const who = page?.host || page?.team
      if (!ev || !who) {
        s.state = 'notfound'
        return
      }
      s.owner = {
        name: String(who.display_name || who.title || who.name || ''),
        photo: String(who.photo || who.logo || ''),
        team: !!page.team && !page.host,
      }
      s.event = {
        ...ev,
        questions: (ev.questions || []).map((q: any) => ({ ...q, options: Array.isArray(q.options) ? q.options : [] })),
      }
      s.pageAt = Date.now()
    } catch (e) {
      if (mine !== initSeq) return
      const st = (e as ApiError).status
      s.state = st === 404 ? 'notfound' : st === 429 ? 'ratelimited' : 'error'
      return
    }
    const ev = s.event!
    const pf = parsePrefill(search, ev.questions.map((q) => q.key))
    s.prefill = pf
    if (pf.tz) s.tz = canonicalZone(pf.tz)
    if (pf.name) s.name = pf.name
    if (pf.email) s.email = pf.email
    for (const [k, v] of Object.entries(pf.answers)) s.answers[k] = v

    const nowMonth = new Date().toISOString().slice(0, 7)
    let start = pf.month && inWindow(pf.month) ? pf.month : ev.first_month || nowMonth
    if (!inWindow(start)) start = ev.first_month || nowMonth
    s.month = start
    s.state = 'ready'
    // Prefilled date wins when it has times; otherwise the first free day.
    await loadMonth(start)
    if (mine !== initSeq) return
    if (pf.date && byDate.value[pf.date]) s.date = pf.date
    else if (!(await findFirstFreeDay(start))) {
      if (s.months[s.month] === 'error') s.state = s.monthError === 'notfound' ? 'notfound' : s.monthError === 'ratelimited' ? 'ratelimited' : 'error'
    }
  }

  function pickSlot(iso: string) {
    s.start = iso
    s.step = 'form'
    s.formError = ''
    if (s.state === 'slottaken') s.state = 'ready'
  }
  function back() {
    s.step = 'pick'
    s.state = s.state === 'slottaken' ? 'ready' : s.state
  }

  // ---- form ----
  const EMAIL_RE = /^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[^\s@<>]{2,}$/
  function validate(consentText: string): Record<string, string> {
    const e: Record<string, string> = {}
    const name = s.name.trim()
    if (!name) e.name = __('Enter your name.')
    else if (name.length > 100) e.name = __('Use 100 characters or fewer.')
    const email = s.email.trim()
    if (!email) e.email = __('Enter your email address.')
    else if (email.length > 254 || !EMAIL_RE.test(email)) e.email = __('Enter an email address like name@example.com.')
    for (const q of s.event?.questions || []) {
      const a = questionAnswer(q, s.answers[q.key]).trim()
      const type = q.type.toLowerCase()
      if (q.required && type === 'checkbox' && a !== 'Yes') e['q:' + q.key] = __('Tick this box to book.')
      else if (q.required && !a) e['q:' + q.key] = __('Answer this question to book.')
      else if (a && type === 'email' && !EMAIL_RE.test(a)) e['q:' + q.key] = __('Enter an email address like name@example.com.')
      else if (a.length > 1000) e['q:' + q.key] = __('Use 1000 characters or fewer.')
    }
    if (consentText && !s.consent) e.consent = __('Tick the box to agree, then confirm.')
    if (s.event?.captcha_site_key && !s.captcha) e.captcha = __('Complete the check, then confirm again.')
    return e
  }

  // The server reads 'checkboxes' as a list and 'checkbox' as a boolean; everything else as text.
  function answersPayload(): Record<string, string | string[] | boolean> {
    const out: Record<string, string | string[] | boolean> = {}
    for (const q of s.event?.questions || []) {
      const type = q.type.toLowerCase().replace(/[\s_-]+/g, ' ')
      const raw = s.answers[q.key]
      if (type === 'checkboxes') {
        const picked = Array.isArray(raw) ? raw.map(String) : []
        if (picked.length) out[q.key] = picked
      } else if (type === 'checkbox') {
        out[q.key] = raw === true || raw === 'Yes'
      } else {
        const a = questionAnswer(q, raw).trim()
        if (a) out[q.key] = a
      }
    }
    return out
  }

  const fieldKey = (k: string) => (k === 'name' || k === 'email' || k === 'consent' || k === 'captcha' ? k : 'q:' + k)
  /** The words for a field the server turned down, by field (the server's own sentence is not used). */
  function serverFieldMessage(k: string): string {
    if (k === 'email') return __('Enter an email address like name@example.com.')
    if (k === 'consent') return __('Tick the box to agree, then confirm.')
    if (k === 'captcha') return __('Complete the check, then confirm again.')
    return __('Check this answer and confirm again.')
  }

  function keyScope(): string {
    return `create:${s.eventRef}:${s.start}:${s.email.trim().toLowerCase()}`
  }

  /** Returns true when the booking was made (or replayed). */
  async function submit(consentText: string): Promise<boolean> {
    if (s.submitting || !s.start) return false
    s.fieldErrors = validate(consentText)
    if (Object.keys(s.fieldErrors).length) return false
    // Offline: nothing is sent and nothing is lost; the form says so under the button (ux spec 44 §4.3).
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      s.formError = 'offline'
      return false
    }
    s.submitting = true
    s.formError = ''
    const scope = keyScope()
    // The server refuses a booking sent sooner than min_fill_seconds after the page loaded (SEC-04); a person is
    // rarely that fast, but a prefilled link can be, so wait out the rest instead of failing.
    const minMs = s.event?.form_stamp ? (Number(s.event.min_fill_seconds) || 0) * 1000 + 300 : 0
    const wait = minMs - (Date.now() - s.pageAt)
    if (wait > 0) await new Promise((r) => setTimeout(r, wait))
    const captcha = s.captcha
    try {
      const res = await api.post<{ booking: PublicBooking; manage_token: string; ics: string; replayed: boolean }>(
        'public.create_booking',
        {
          event_ref: s.eventRef,
          start: s.start,
          name: s.name.trim(),
          email: s.email.trim(),
          tz: s.tz,
          answers: answersPayload(),
          consent: !!s.consent,
          idempotency_key: getAttemptKey(scope),
          website: s.website,
          form_stamp: s.event?.form_stamp || '',
          captcha,
        },
      )
      clearAttemptKey(scope)
      s.confirmation = {
        booking: res.booking,
        manageToken: res.replayed ? '' : res.manage_token || '',
        ics: res.ics || '',
        replayed: !!res.replayed || !res.manage_token,
        email: s.email.trim(),
      }
      return true
    } catch (e) {
      const err = e as ApiError
      const code = err.code
      if (code === 'SLOT_TAKEN') {
        clearAttemptKey(scope)
        s.start = ''
        s.state = 'slottaken'
        await refreshSlots()
        const d = byDate.value[s.date] ? s.date : firstDay(s.month) || firstDay()
        s.date = d
      } else if (code === 'EMAIL_CAP') {
        s.state = 'emailcap'
      } else if (code === 'OUTSIDE_WINDOW') {
        s.outside = {
          earliest: String(err.data?.earliest || s.event?.first_month || ''),
          latest: String(err.data?.latest || s.event?.last_month || ''),
          notice: String(err.data?.notice || ''),
        }
        clearAttemptKey(scope)
        s.state = err.data?.reason === 'too_soon' ? 'toosoon' : 'outside'
      } else if (code === 'INVALID') {
        // Our own words for each field the server named; its sentence is never shown (plan R-17, ux spec 44 §4.3).
        const f: Record<string, string> = {}
        for (const k of (err.data?.fields as string[]) || []) f[fieldKey(k)] = serverFieldMessage(k)

        s.fieldErrors = f
        if (!Object.keys(f).length) s.formError = 'error'
      } else if (err.status === 429 || code === 'RATE_LIMITED') {
        s.formError = 'ratelimited'
      } else if (typeof navigator !== 'undefined' && navigator.onLine === false) {
        s.formError = 'offline'
      } else {
        // Dropped answer, 5xx, offline: the key stays, so the retry is the same attempt.
        s.formError = 'error'
      }
      return false
    } finally {
      s.submitting = false
      if (captcha) {
        s.captcha = ''
        s.captchaRound++
      }
    }
  }

  /** After 'That time was just taken': back to the times with the answers kept and the first free day chosen. */
  function showOtherTimes() {
    s.state = 'ready'
    s.step = 'pick'
    s.start = ''
    s.date = firstDay(s.month) || firstDay()
  }

  function showFirstOpenDate() {
    s.state = 'ready'
    s.step = 'pick'
    s.start = ''
    if (s.event?.first_month) void setMonth(s.event.first_month).then(() => (s.date = firstDay(s.month)))
  }

  return reactive(Object.assign(s, {
    byDate,
    availableDays,
    daySlots,
    minDate,
    maxDate,
    monthHasTimes,
    monthLoading,
    monthLoaded,
    selectedSlot,
    slotLabel,
    init,
    loadMonth,
    setMonth,
    selectDate,
    setZone,
    setHour12,
    pickSlot,
    back,
    submit,
    showOtherTimes,
    showFirstOpenDate,
    inWindow,
  }))
}
export type BookingStore = ReturnType<typeof createBookingStore>
