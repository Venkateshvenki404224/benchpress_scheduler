<script setup lang="ts">
// /book/r#<token> (and /book/e/r#<token> in an embed): look at, reschedule or cancel one booking (owner fe2, T-32;
// ux spec 44 §7.1, §1.9 T6, §9 row 5; plan 40 §4 G-04).
// Rules (plan §3, §8; V-02):
//  - The token is read from location.hash only, never the path or the query. It is checked for shape first; a
//    malformed, unknown, used or expired token shows the same "This link no longer works" screen (state-notfound).
//    The server answers the same for all of them, so the page cannot tell them apart.
//  - Loading is a POST (get_booking). Nothing changes until the invitee presses a button, and each button POSTs.
//  - Reschedule reads the free times by POST with reschedule_token (the booking's own slot counts as free on the
//    server). After a reschedule the hash holds the new token; the old link shows the not-found screen.
//  - Plain text only, no v-html. The token lives in memory and in the hash, never in storage or logs.
//  - The server sends no-store and no-referrer for /book/r (security/headers.py); this page adds no query string.
// Kit only: UiButton for every button and button link, CancelDialog on UiAlertDialog (loaded on demand), the guest
// pickers.
// T6: Reschedule (a click), a day, a time, Confirm new time: 3 decisions, nothing typed.
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { api, ApiError } from '@/api'
import { __, pageLocale } from '@/i18n'
import { boot } from '@/boot'
import { canonicalZone } from '@/lib/zones'
import { pageTitleFor } from '@/stores/branding'
import { addMonth, defaultHour12, detectZone, lastDayOf, weekStartIndex, zoneText, type PublicBooking } from '@/stores/booking'
import { clearAttemptKey, formatTime, getAttemptKey, groupByLocalDate, isValidTimeZone, type Slot } from '@/guest/lib'
import { UiButton } from '@/components/ui'
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
import SlotCalendar from '@/components/guest/SlotCalendar.vue'
import SlotList from '@/components/guest/SlotList.vue'
import ZonePicker from '@/components/guest/ZonePicker.vue'
import Confirmation from '@/components/guest/Confirmation.vue'
import { useIsEmbed } from '@/components/guest/guestKit'

// T-33: the cancel dialog (UiAlertDialog, UiTextarea) is fetched on demand: when the visitor reaches for "Cancel
// booking" (pointer over it, focus, touch) or presses it, never with the page. A failed fetch is retried twice.
const loadCancel = () => import('@/components/guest/CancelDialog.vue')
const prefetchCancel = () => void loadCancel().catch(() => null)
const CancelDialog = defineAsyncComponent({
  loader: loadCancel,
  onError: (_e, retry, fail, attempts) => (attempts <= 2 ? setTimeout(retry, 800) : fail()),
})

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
const cancelWanted = ref(false) // mounts CancelDialog (and so loads it) the first time it is opened
const cancelError = ref('')
const justCancelled = ref(false)

// Our own words for every outcome (ux spec 44 §7.1); a server sentence is never shown.
const W = {
  taken: () => __('That time was just taken. Pick another time.'),
  closed: () => __('That time is not open for booking. Pick another time.'),
  tooMany: () => __('Too many tries from this network. Wait a few minutes, then try again.'),
  notMoved: () => __('Your booking was not moved. Check your connection and try again.'),
  offline: () => __('You are offline. Your booking is unchanged. Try again when you are back online.'),
  notCancelled: () => __('Your booking was not cancelled. Check your connection and try again.'),
}
const isOffline = () => typeof navigator !== 'undefined' && navigator.onLine === false
const isRateLimited = (e: ApiError) => e?.status === 429 || e?.code === 'RATE_LIMITED'

function readToken(): string {
  const h = window.location.hash.replace(/^#/, '')
  return TOKEN_RE.test(h) ? h : ''
}
function fail(e: unknown): Page {
  const err = e as ApiError
  if (isRateLimited(err)) return 'ratelimited'
  if (err?.status === 404 || err?.status === 400 || err?.status === 403 || err?.code === 'NOT_FOUND' || err?.code === 'INVALID') return 'notfound'
  return 'error'
}
function setHash(t: string) {
  window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search + '#' + t)
}
function focusOn(id: string) {
  void nextTick(() => document.getElementById(id)?.focus())
}

// ---- load ----
async function load() {
  token.value = readToken()
  booking.value = null
  view.value = 'summary'
  notice.value = ''
  justCancelled.value = false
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
    focusOn('booked-heading')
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
const pending = computed(() => status.value === 'Pending')
const cancelled = computed(() => justCancelled.value || status.value === 'Cancelled')
const canReschedule = computed(() => !cancelled.value && booking.value?.can_reschedule !== false && !!token.value)
const canCancel = computed(() => !cancelled.value && booking.value?.can_cancel !== false && !!token.value)
const hostNames = computed(() => (booking.value?.hosts || []).map((h) => h.display_name).filter(Boolean).join(', '))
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
const noTimes = computed(() => months[month.value] === 'ok' && !availableDays.value.some((d) => d.startsWith(month.value)))
const monthName = computed(() => {
  if (!MONTH_RE.test(month.value)) return ''
  try {
    return new Intl.DateTimeFormat(pageLocale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(month.value + '-15T12:00:00Z'))
  } catch {
    return month.value
  }
})
const label = (iso: string) => formatTime(iso, tz.value, hour12.value, pageLocale())
const inWindow = (m: string) => MONTH_RE.test(m) && (!win.first || m >= win.first) && (!win.last || m <= win.last)

async function loadMonth(m: string, force = false) {
  if (!inWindow(m) || (!force && months[m] === 'ok') || months[m] === 'loading') return
  months[m] = 'loading'
  try {
    const res = await api.post<{ slots: Slot[] }>('public.get_slots', { event_ref: eventRef.value, month: m, reschedule_token: token.value })
    // The booking's own time is not a new time: the server refuses it (INVALID), so it is never offered (T-40 report).
    const own = booking.value ? Date.parse(booking.value.start) : NaN
    for (const s of res?.slots || []) {
      if (s && typeof s.start === 'string' && Date.parse(s.start) !== own) slots[s.start] = { start: s.start, seats_left: s.seats_left }
    }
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
  focusOn('resched-heading')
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
}
async function onMonth(m: string) {
  if (!inWindow(m) || m === month.value) return
  month.value = m
  await loadMonth(m)
  if (!date.value.startsWith(m) && firstDay(m)) date.value = firstDay(m)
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
  focusOn('confirm-heading')
}
function backToTimes() {
  view.value = 'pick'
  notice.value = ''
  focusOn('resched-heading')
}
function backToSummary() {
  view.value = 'summary'
  notice.value = ''
  focusOn('booked-heading')
}

async function reschedule() {
  if (busy.value || !chosen.value || !booking.value) return
  notice.value = ''
  if (isOffline()) {
    notice.value = W.offline()
    return
  }
  busy.value = true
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
    focusOn('booked-heading')
  } catch (e) {
    const err = e as ApiError
    if (err.code === 'SLOT_TAKEN') {
      clearAttemptKey(scope)
      notice.value = W.taken()
      view.value = 'pick'
      chosen.value = ''
      for (const k of Object.keys(slots)) delete slots[k]
      await Promise.all(Object.keys(months).filter((m) => months[m] === 'ok').map((m) => loadMonth(m, true)))
      date.value = byDate.value[date.value] ? date.value : firstDay(month.value) || firstDay()
      focusOn('resched-heading')
    } else if (err.code === 'OUTSIDE_WINDOW') {
      clearAttemptKey(scope)
      notice.value = W.closed()
      view.value = 'pick'
      chosen.value = ''
      focusOn('resched-heading')
    } else if (err.status === 404 || err.code === 'NOT_FOUND') {
      page.value = 'notfound'
    } else if (isRateLimited(err)) {
      notice.value = W.tooMany()
    } else {
      // Dropped answer, 5xx, offline: the key stays, so pressing the button again is the same attempt.
      notice.value = isOffline() ? W.offline() : W.notMoved()
    }
  } finally {
    busy.value = false
  }
}

function openCancel() {
  cancelError.value = ''
  cancelWanted.value = true
  cancelOpen.value = true
}
async function cancelBooking(reason: string) {
  if (busy.value) return
  cancelError.value = ''
  if (isOffline()) {
    cancelError.value = W.offline()
    return
  }
  busy.value = true
  try {
    await api.post('public.cancel_booking', { token: token.value, reason })
    justCancelled.value = true
    if (booking.value) booking.value = { ...booking.value, status: 'Cancelled' }
    cancelOpen.value = false
    view.value = 'summary'
    focusOn('booked-heading')
  } catch (e) {
    const err = e as ApiError
    if (err.status === 404 || err.code === 'NOT_FOUND') {
      cancelOpen.value = false
      page.value = 'notfound'
    } else if (isRateLimited(err)) cancelError.value = W.tooMany()
    else cancelError.value = isOffline() ? W.offline() : W.notCancelled()
  } finally {
    busy.value = false
  }
}

// "Thursday 17 December 2026, 9:00 to 9:30 am, Asia/Kolkata (GMT+5:30)": the same form as the confirmation.
function whenText(startIso: string, endIso: string): string {
  try {
    const day = new Intl.DateTimeFormat(pageLocale(), { dateStyle: 'full', timeZone: tz.value }).format(new Date(startIso))
    return `${day}, ${__('{0} to {1}', [label(startIso), label(endIso)])}, ${zoneText(tz.value, startIso)}`
  } catch {
    return startIso
  }
}
const durationMs = computed(() => {
  const b = booking.value
  if (!b) return 0
  const d = new Date(b.end).getTime() - new Date(b.start).getTime()
  return Number.isFinite(d) && d > 0 ? d : (b.duration_minutes || 0) * 60000
})
const oldWhen = computed(() => (booking.value ? whenText(booking.value.start, booking.value.end) : ''))
const newWhen = computed(() => (chosen.value ? whenText(chosen.value, new Date(new Date(chosen.value).getTime() + durationMs.value).toISOString()) : ''))
</script>

<template>
  <GuestShell noindex :wide="view === 'pick'">
    <StateScreens v-if="page === 'loading'" kind="loading" />
    <!-- Wrong, used or expired link: one screen for all (the server answers the same); testid kept for the specs. -->
    <StateScreens v-else-if="page === 'notfound'" kind="expired" page data-testid="state-notfound" />
    <StateScreens v-else-if="page === 'error' || page === 'ratelimited'" :kind="page" page @action="load" />

    <section
      v-else-if="booking"
      class="w-full w2:rounded-surface w2:border w2:border-line w2:bg-paper-2"
      data-testid="manage-page"
    >
      <div class="py-5 w2:p-6">
        <!-- Summary, and the done view after a reschedule: the booking with the manage actions -->
        <div v-if="view === 'summary' || view === 'done'" :data-testid="view === 'done' ? 'manage-done' : undefined">
          <Confirmation
            :booking="booking"
            :tz="tz"
            :hour12="hour12"
            :email="email"
            :ics="ics"
            :manage-token="token"
            :mode="view === 'done' && !cancelled ? 'rescheduled' : 'manage'"
            :level="1"
          >
            <template #actions>
              <div v-if="cancelled" class="mt-6">
                <UiButton v-if="bookAgain" :to="bookAgain" variant="primary" size="touch" class="w-full" data-testid="book-again">{{ __('Book another time') }}</UiButton>
              </div>
              <div v-else-if="canReschedule || canCancel" class="mt-6 flex flex-col gap-2 w2:flex-row" data-testid="manage-actions">
                <UiButton v-if="canReschedule" size="touch" class="w-full w2:w-auto w2:flex-1" icon="lucide-calendar-clock" data-testid="manage-reschedule" @click="startReschedule">{{
                  __('Reschedule')
                }}</UiButton>
                <UiButton v-if="canCancel" variant="danger" size="touch" class="w-full w2:w-auto w2:flex-1" icon="lucide-calendar-x" data-testid="manage-cancel" @pointerenter="prefetchCancel" @focus="prefetchCancel" @touchstart.passive="prefetchCancel" @click="openCancel">{{
                  pending ? __('Cancel request') : __('Cancel booking')
                }}</UiButton>
              </div>
              <p v-else-if="!token" class="mt-6 text-sm text-ink-2" data-testid="conf-replay">{{ __('Your reschedule and cancel links are in your confirmation email.') }}</p>
              <p v-else class="mt-6 text-sm text-ink-2" data-testid="manage-locked">
                {{ __('This booking can no longer be changed here because it has started or ended. Reply to your confirmation email to reach the host.') }}
              </p>
            </template>
          </Confirmation>
        </div>

        <!-- Reschedule, step 1: pick a new time -->
        <div v-else-if="view === 'pick'">
          <h1 id="resched-heading" tabindex="-1" class="text-xl font-semibold text-ink focus:outline-none">{{ __('Pick a new time') }}</h1>
          <p class="mt-1 break-words text-sm tabular-nums text-ink-2" data-testid="resched-old">{{ __('Now booked: {0}', [oldWhen]) }}</p>
          <p v-if="notice" class="mt-4 flex items-start gap-2 rounded-control bg-warn-soft p-3 text-sm text-ink" role="alert" data-testid="manage-notice">
            <span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ notice }}
          </p>
          <div class="mt-5 grid gap-5 w2:grid-cols-2">
            <div class="min-w-0">
              <StateScreens
                v-if="monthErr === 'error' || monthErr === 'ratelimited'"
                :kind="monthErr === 'ratelimited' ? 'ratelimited' : 'error'"
                @action="loadMonth(month, true)"
              />
              <template v-else>
                <SlotCalendar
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
                <div v-if="noTimes" class="mt-4">
                  <StateScreens kind="nomonth" :month="monthName" data-testid="manage-nomonth" @action="onMonth(addMonth(month, 1))" />
                </div>
              </template>
            </div>
            <div class="min-w-0 border-t border-line pt-5 w2:border-s w2:border-t-0 w2:ps-5 w2:pt-0">
              <SlotList ref="times" :date="date" :slots="daySlots" :tz="tz" :hour12="hour12" :selected="chosen" :label="label" @pick="onPick">
                <template #zone>
                  <ZonePicker :tz="tz" :hour12="hour12" @update:tz="onZone" @update:hour12="(v: boolean) => (hour12 = v)" />
                </template>
              </SlotList>
            </div>
          </div>
          <div class="mt-6">
            <UiButton variant="quiet" size="touch" data-testid="resched-back" @click="backToSummary">{{ __('Keep my current time') }}</UiButton>
          </div>
        </div>

        <!-- Reschedule, step 2: confirm the new time -->
        <div v-else-if="view === 'confirm'" class="w-full max-w-md">
          <h1 id="confirm-heading" tabindex="-1" class="text-xl font-semibold text-ink focus:outline-none">{{ __('Confirm the new time') }}</h1>
          <p class="mt-1 break-words text-md text-ink-2">{{ booking.event_title }}</p>
          <dl class="mt-5 flex flex-col gap-3 rounded-control bg-sunk p-3 text-md">
            <div>
              <dt class="text-sm text-ink-2">{{ __('Current time') }}</dt>
              <dd class="tabular-nums text-ink-2 line-through" data-testid="resched-current">{{ oldWhen }}</dd>
            </div>
            <div>
              <dt class="text-sm text-ink-2">{{ __('New time') }}</dt>
              <dd class="font-semibold tabular-nums text-ink" data-testid="resched-new">{{ newWhen }}</dd>
            </div>
          </dl>
          <p v-if="notice" class="mt-4 flex items-start gap-2 rounded-control bg-warn-soft p-3 text-sm text-ink" role="alert" data-testid="manage-notice">
            <span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ notice }}
          </p>
          <div class="mt-6 flex flex-col gap-2">
            <UiButton variant="primary" size="touch" class="w-full" :loading="busy" data-testid="resched-confirm" @click="reschedule">{{ __('Confirm new time') }}</UiButton>
            <UiButton size="touch" class="w-full" :disabled="busy" data-testid="resched-other" @click="backToTimes">{{ __('Pick another time') }}</UiButton>
          </div>
        </div>
      </div>
      <CancelDialog v-if="cancelWanted" v-model:open="cancelOpen" :busy="busy" :error="cancelError" :who="hostNames" :pending="pending" @confirm="cancelBooking" />
    </section>
  </GuestShell>
</template>
