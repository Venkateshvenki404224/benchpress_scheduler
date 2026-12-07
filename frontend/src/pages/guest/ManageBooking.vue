<script setup lang="ts">
// /book/r#<token> (and /book/e/r#<token> in an embed): look at, reschedule or cancel one booking (owner fe2, T-34).
// Rules (plan §3, §8; V-02):
//  - The token is read from location.hash only, never the path or the query. It is checked for shape first; a
//    malformed or unknown token shows the same generic 'Page not found' screen as any dead link.
//  - Loading is a POST (get_booking). Nothing changes until the invitee presses a button, and each button POSTs.
//  - Reschedule reads the free times by POST with reschedule_token (the booking's own slot counts as free on the
//    server). After a reschedule the hash holds the new token; the old link shows the not-found screen.
//  - Plain text only, no v-html. The token lives in memory and in the hash, never in storage or logs.
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { api, ApiError } from '@/api'
import { __ } from '@/i18n'
import { boot } from '@/boot'
import { canonicalZone } from '@/lib/zones'
import { pageTitleFor } from '@/stores/branding'
import { addMonth, defaultHour12, detectZone, lastDayOf, weekStartIndex, zoneText, type PublicBooking } from '@/stores/booking'
import { clearAttemptKey, formatTime, getAttemptKey, groupByLocalDate, isValidTimeZone, type Slot } from '@/guest/lib'
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
import SlotCalendar from '@/components/guest/SlotCalendar.vue'
import SlotList from '@/components/guest/SlotList.vue'
import ZonePicker from '@/components/guest/ZonePicker.vue'
import Confirmation from '@/components/guest/Confirmation.vue'
import CancelDialog from '@/components/guest/CancelDialog.vue'
import { useIsEmbed } from '@/components/guest/guestKit'

const embed = useIsEmbed()
const TOKEN_RE = /^[A-Za-z0-9_-]{20,128}$/
const MONTH_RE = /^\d{4}-(0[1-9]|1[0-2])$/

type Page = 'loading' | 'notfound' | 'error' | 'ratelimited' | 'ready'
type View = 'summary' | 'pick' | 'confirm' | 'done'

const page = ref<Page>('loading')
const view = ref<View>('summary')
const token = ref('')
const booking = ref<PublicBooking | null>(null)
const eventRef = ref('')
const ics = ref('')
const email = ref('')
const tz = ref(detectZone())
const hour12 = ref(defaultHour12())
const weekStart = weekStartIndex(boot.week_start)
const busy = ref(false)
const notice = ref('')
const cancelOpen = ref(false)
const cancelError = ref('')
const justCancelled = ref(false)

function readToken(): string {
  const h = window.location.hash.replace(/^#/, '')
  return TOKEN_RE.test(h) ? h : ''
}
function fail(e: unknown): Page {
  const st = (e as ApiError)?.status
  if (st === 429) return 'ratelimited'
  if (st === 404 || st === 400 || st === 403 || (e as ApiError)?.code === 'NOT_FOUND' || (e as ApiError)?.code === 'INVALID') return 'notfound'
  return 'error'
}
function setHash(t: string) {
  window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search + '#' + t)
}
function focusHeading() {
  void nextTick(() => document.getElementById('booked-heading')?.focus() || document.getElementById('manage-heading')?.focus())
}

// ---- load ----
async function load() {
  token.value = readToken()
  booking.value = null
  view.value = 'summary'
  notice.value = ''
  if (!token.value) {
    page.value = 'notfound'
    return
  }
  page.value = 'loading'
  try {
    const res = await api.post<any>('public.get_booking', { token: token.value })
    if (!res?.booking?.uid) {
      page.value = 'notfound'
      return
    }
    booking.value = res.booking
    eventRef.value = typeof res.event_ref === 'string' ? res.event_ref : ''
    ics.value = String(res.ics || '')
    email.value = String(res.invitee_email || '')
    tz.value = isValidTimeZone(res.booking.invitee_tz) ? canonicalZone(res.booking.invitee_tz) : detectZone()
    page.value = 'ready'
    document.title = pageTitleFor(res.booking.event_title || '')
    focusHeading()
  } catch (e) {
    page.value = fail(e)
  }
}
onMounted(() => {
  void load()
  window.addEventListener('hashchange', load)
})
onBeforeUnmount(() => window.removeEventListener('hashchange', load))

const status = computed(() => booking.value?.status || '')
const cancelled = computed(() => justCancelled.value || status.value === 'Cancelled')
const canReschedule = computed(() => !cancelled.value && booking.value?.can_reschedule !== false && !!token.value)
const canCancel = computed(() => !cancelled.value && booking.value?.can_cancel !== false && !!token.value)
const bookAgain = computed(() => {
  const m = /^(h|t)\/([a-z0-9-]{1,80})\/([a-z0-9-]{1,80})$/.exec(eventRef.value)
  if (!m) return null
  return `${embed ? '/e' : ''}${m[1] === 't' ? '/team' : ''}/${m[2]}/${m[3]}`
})

// ---- reschedule: free times by POST with the token ----
const slots = reactive<Record<string, Slot>>({})
const months = reactive<Record<string, 'loading' | 'ok' | 'error'>>({})
const monthErr = ref('')
const month = ref('')
const date = ref('')
const chosen = ref('')
const win = reactive({ first: '', last: '' })
const times = ref<InstanceType<typeof SlotList> | null>(null)

const byDate = computed(() => groupByLocalDate(Object.values(slots), tz.value))
const availableDays = computed(() => Object.keys(byDate.value))
const daySlots = computed<Slot[]>(() => byDate.value[date.value] || [])
const minDate = computed(() => (win.first ? win.first + '-01' : undefined))
const maxDate = computed(() => (win.last ? lastDayOf(win.last) : undefined))
const monthLoading = computed(() => months[month.value] === 'loading')
const label = (iso: string) => formatTime(iso, tz.value, hour12.value)
const inWindow = (m: string) => MONTH_RE.test(m) && (!win.first || m >= win.first) && (!win.last || m <= win.last)

async function loadMonth(m: string, force = false) {
  if (!inWindow(m) || (!force && months[m] === 'ok') || months[m] === 'loading') return
  months[m] = 'loading'
  try {
    const res = await api.post<{ slots: Slot[] }>('public.get_slots', { event_ref: eventRef.value, month: m, reschedule_token: token.value })
    for (const s of res?.slots || []) if (s && typeof s.start === 'string') slots[s.start] = { start: s.start, seats_left: s.seats_left }
    months[m] = 'ok'
    monthErr.value = ''
  } catch (e) {
    months[m] = 'error'
    const f = fail(e)
    monthErr.value = f === 'notfound' ? 'notfound' : f === 'ratelimited' ? 'ratelimited' : 'error'
  }
}
function firstDay(m?: string): string {
  return availableDays.value.find((d) => !m || d.startsWith(m)) || ''
}
async function startReschedule() {
  notice.value = ''
  chosen.value = ''
  view.value = 'pick'
  for (const k of Object.keys(slots)) delete slots[k]
  for (const k of Object.keys(months)) delete months[k]
  monthErr.value = ''
  if (!win.first) {
    // The booking window of the event type (first and last month) comes from the public page; a failure only
    // means the calendar is not bounded.
    try {
      const pg = await api.get<any>('public.get_public_page', { event_ref: eventRef.value, preview: 0 })
      win.first = MONTH_RE.test(pg?.event?.first_month || '') ? pg.event.first_month : ''
      win.last = MONTH_RE.test(pg?.event?.last_month || '') ? pg.event.last_month : ''
    } catch {
      // unbounded
    }
  }
  const nowMonth = new Date().toISOString().slice(0, 7)
  let m = booking.value ? new Date(booking.value.start).toISOString().slice(0, 7) : nowMonth
  if (m < nowMonth) m = nowMonth
  if (win.first && m < win.first) m = win.first
  if (win.last && m > win.last) m = win.last
  month.value = m
  date.value = ''
  for (let i = 0; i < 12 && inWindow(m); i++) {
    month.value = m
    await loadMonth(m)
    if (months[m] === 'error') break
    const d = firstDay(m)
    if (d) {
      date.value = d
      break
    }
    m = addMonth(m, 1)
  }
  if (monthErr.value === 'notfound') page.value = 'notfound'
  await nextTick()
  document.getElementById('resched-heading')?.focus()
}
async function onMonth(m: string) {
  if (!inWindow(m) || m === month.value) return
  month.value = m
  await loadMonth(m)
}
function onDate(d: string | null) {
  if (d) date.value = d
}
function onZone(z: string) {
  if (!isValidTimeZone(z) || z === tz.value) return
  tz.value = z
  if (!byDate.value[date.value]) date.value = firstDay(month.value) || firstDay()
}
function onPick(iso: string) {
  chosen.value = iso
  notice.value = ''
  view.value = 'confirm'
  focusHeading()
}
function backToTimes() {
  view.value = 'pick'
  notice.value = ''
}
function backToSummary() {
  view.value = 'summary'
  notice.value = ''
  focusHeading()
}

async function reschedule() {
  if (busy.value || !chosen.value || !booking.value) return
  busy.value = true
  notice.value = ''
  const scope = `reschedule:${booking.value.uid}:${chosen.value}`
  try {
    const res = await api.post<{ booking: PublicBooking; manage_token: string; ics: string; replayed: boolean }>('public.reschedule_booking', {
      token: token.value,
      start: chosen.value,
      idempotency_key: getAttemptKey(scope),
    })
    clearAttemptKey(scope)
    booking.value = { ...booking.value, ...res.booking }
    ics.value = String(res.ics || '')
    // New token: the old link is dead. On a replay the server sends none (the mail already has it).
    token.value = res.manage_token || ''
    if (token.value) setHash(token.value)
    view.value = 'done'
    focusHeading()
  } catch (e) {
    const err = e as ApiError
    if (err.code === 'SLOT_TAKEN') {
      clearAttemptKey(scope)
      notice.value = __('That time was just taken. Please pick another time.')
      view.value = 'pick'
      chosen.value = ''
      for (const k of Object.keys(slots)) delete slots[k]
      await Promise.all(Object.keys(months).filter((m) => months[m] === 'ok').map((m) => loadMonth(m, true)))
      date.value = byDate.value[date.value] ? date.value : firstDay(month.value) || firstDay()
    } else if (err.code === 'OUTSIDE_WINDOW') {
      clearAttemptKey(scope)
      notice.value = __('That time is not open for booking. Please pick another time.')
      view.value = 'pick'
      chosen.value = ''
    } else if (err.status === 404 || err.code === 'NOT_FOUND') {
      page.value = 'notfound'
    } else if (err.status === 429) {
      notice.value = __('Too many tries. Please wait a few minutes and try again.')
    } else {
      // Dropped answer, 5xx, offline: the key stays, so pressing the button again is the same attempt.
      notice.value = __('We could not reschedule. Check your connection and try again.')
    }
  } finally {
    busy.value = false
  }
}

async function cancelBooking(reason: string) {
  if (busy.value) return
  busy.value = true
  cancelError.value = ''
  try {
    await api.post('public.cancel_booking', { token: token.value, reason })
    justCancelled.value = true
    if (booking.value) booking.value = { ...booking.value, status: 'Cancelled' }
    cancelOpen.value = false
    view.value = 'summary'
    focusHeading()
  } catch (e) {
    const err = e as ApiError
    if (err.status === 404 || err.code === 'NOT_FOUND') {
      cancelOpen.value = false
      page.value = 'notfound'
    } else if (err.status === 429) cancelError.value = __('Too many tries. Please wait a few minutes and try again.')
    else cancelError.value = __('We could not cancel. Check your connection and try again.')
  } finally {
    busy.value = false
  }
}

const newWhen = computed(() => {
  if (!chosen.value) return ''
  const day = new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeZone: tz.value }).format(new Date(chosen.value))
  return `${day}, ${label(chosen.value)}, ${zoneText(tz.value)}`
})
const oldWhen = computed(() => {
  if (!booking.value) return ''
  const day = new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeZone: tz.value }).format(new Date(booking.value.start))
  return `${day}, ${label(booking.value.start)}, ${zoneText(tz.value)}`
})
</script>

<template>
  <GuestShell noindex :wide="view === 'pick'">
    <StateScreens v-if="page === 'loading'" kind="loading" />
    <StateScreens v-else-if="page === 'notfound'" kind="notfound" />
    <StateScreens v-else-if="page === 'error' || page === 'ratelimited'" :kind="page" @action="load" />

    <section v-else-if="booking" class="mx-auto w-full" :class="view === 'pick' ? 'max-w-[760px]' : 'max-w-[520px]'" data-testid="manage-page">
      <div class="panel p-4 sm:p-6">
        <!-- Summary and done: the confirmation card with the manage buttons -->
        <Confirmation
          v-if="view === 'summary' || view === 'done'"
          :booking="booking"
          :tz="tz"
          :hour12="hour12"
          :email="email"
          :ics="ics"
          :manage-token="token"
          :mode="view === 'done' ? 'rescheduled' : 'manage'"
        >
          <template #actions>
            <div v-if="cancelled" class="mt-5 text-center">
              <RouterLink v-if="bookAgain" :to="bookAgain" class="btn btn-primary min-h-11" data-testid="book-again">{{ __('Book another time') }}</RouterLink>
            </div>
            <div v-else-if="canReschedule || canCancel" class="mt-5 flex flex-col gap-2 sm:flex-row sm:justify-center" data-testid="manage-actions">
              <button v-if="canReschedule" type="button" class="btn btn-primary min-h-11 justify-center" data-testid="manage-reschedule" @click="startReschedule">{{ __('Reschedule') }}</button>
              <button v-if="canCancel" type="button" class="btn btn-outline min-h-11 justify-center" data-testid="manage-cancel" @click="(cancelError = ''), (cancelOpen = true)">{{ __('Cancel booking') }}</button>
            </div>
            <p v-else-if="!token" class="mt-4 text-center text-sm text-ink-muted" data-testid="conf-replay">{{ __('Your reschedule and cancel links are in your confirmation email.') }}</p>
            <p v-else class="mt-4 text-center text-sm text-ink-muted" data-testid="manage-locked">{{ __('This booking can no longer be changed here.') }}</p>
          </template>
        </Confirmation>

        <!-- Reschedule: pick a time -->
        <div v-else-if="view === 'pick'">
          <h2 id="resched-heading" tabindex="-1" class="text-bc-title text-ink focus:outline-none">{{ __('Pick a new time') }}</h2>
          <p class="mt-1 text-sm text-ink-muted">{{ booking.event_title }} · {{ __('now {0}', [oldWhen]) }}</p>
          <p v-if="notice" class="mt-3 rounded-md bg-bc-warning-bg p-3 text-sm text-bc-warning-ink" role="alert" data-testid="manage-notice">{{ notice }}</p>
          <div class="mt-4 grid gap-4 w2:grid-cols-[340px_minmax(0,1fr)]">
            <div class="min-w-0">
              <StateScreens v-if="monthErr === 'error' || monthErr === 'ratelimited'" :kind="monthErr === 'ratelimited' ? 'ratelimited' : 'error'" @action="loadMonth(month, true)" />
              <SlotCalendar
                v-else
                :date="date"
                :month="month"
                :available-days="availableDays"
                :min-date="minDate"
                :max-date="maxDate"
                :tz="tz"
                :week-start="weekStart"
                :loading="monthLoading"
                @update:date="onDate"
                @update:month="onMonth"
              />
              <div class="mt-4 border-t border-line pt-3">
                <ZonePicker :tz="tz" :hour12="hour12" @update:tz="onZone" @update:hour12="(v: boolean) => (hour12 = v)" />
              </div>
            </div>
            <div class="min-w-0 border-t border-line pt-4 w2:border-l w2:border-t-0 w2:pl-4 w2:pt-0">
              <SlotList ref="times" :date="date" :slots="daySlots" :tz="tz" :hour12="hour12" :selected="chosen" :label="label" @pick="onPick" />
              <p v-if="months[month] === 'ok' && !availableDays.some((d) => d.startsWith(month))" class="mt-2 text-sm text-ink-muted" data-testid="manage-nomonth">{{ __('No times this month. Try the next month.') }}</p>
            </div>
          </div>
          <div class="mt-5"><button type="button" class="btn btn-link min-h-11 px-0" data-testid="resched-back" @click="backToSummary">{{ __('Keep my current time') }}</button></div>
        </div>

        <!-- Reschedule: confirm -->
        <div v-else-if="view === 'confirm'">
          <h2 id="booked-heading" tabindex="-1" class="text-bc-title text-ink focus:outline-none">{{ __('Confirm the new time') }}</h2>
          <dl class="mt-4 space-y-3 rounded-md border border-line p-4 text-sm">
            <div><dt class="font-semibold text-ink-muted">{{ __('Now') }}</dt><dd class="text-ink-muted line-through">{{ oldWhen }}</dd></div>
            <div><dt class="font-semibold text-ink-muted">{{ __('New time') }}</dt><dd class="font-semibold text-ink" data-testid="resched-new">{{ newWhen }}</dd></div>
          </dl>
          <p v-if="notice" class="mt-3 rounded-md bg-bc-warning-bg p-3 text-sm text-bc-warning-ink" role="alert" data-testid="manage-notice">{{ notice }}</p>
          <div class="mt-5 flex flex-col gap-2 sm:flex-row sm:justify-end">
            <button type="button" class="btn btn-outline min-h-11 justify-center" :disabled="busy" data-testid="resched-other" @click="backToTimes">{{ __('Pick another time') }}</button>
            <button type="button" class="btn btn-primary min-h-11 justify-center" :disabled="busy" :aria-busy="busy" data-testid="resched-confirm" @click="reschedule">
              {{ busy ? __('Rescheduling') : __('Confirm new time') }}
            </button>
          </div>
        </div>
      </div>
      <CancelDialog v-model:open="cancelOpen" :busy="busy" :error="cancelError" @confirm="cancelBooking" />
    </section>
  </GuestShell>
</template>
