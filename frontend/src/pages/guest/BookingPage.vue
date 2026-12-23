<script setup lang="ts">
// /book/:host/:event, /book/team/:team/:event and their /book/h/, /book/t/ and /book/e/ twins: the booking page
// (owner fe2, T-31; plan 40 G-03; ux spec 44 §4). Who and what, the month, the times with the visitor's zone beside
// them, the form, the confirmation. Three decisions: a day (the first free one is already chosen), a time (a tap
// opens the form at once), Confirm. Kit only; all data rules live in stores/booking.ts. Guest-safe: three rate
// limited calls (get_public_page, get_slots, create_booking), plain text only, no v-html.
// Phone first: below 640 px the parts sit on the page ground between hairlines; from 640 px they share one panel
// (w2: who and what on top, month and times side by side; w3: three columns). The tenant colour marks only the
// selected day, the selected time and the one primary button.
// The form and the confirmation are loaded when needed (fetched in the background once the times are on screen), so
// the first paint carries only the month and the times (plan 40 NF-PRF-01, `yarn check:bundle`).
import { computed, defineAsyncComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { boot } from '@/boot'
import { __, pageLocale } from '@/i18n'
import { postToParent } from '@/lib/parent'
import { pageTitleFor } from '@/stores/branding'
import { addMonth, createBookingStore, weekStartIndex } from '@/stores/booking'
import { UiCollapsible } from '@/components/ui'
import { openPopups } from '@/components/ui/popups'
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
import SlotCalendar from '@/components/guest/SlotCalendar.vue'
import SlotList from '@/components/guest/SlotList.vue'
import ZonePicker from '@/components/guest/ZonePicker.vue'
import { SLUG_RE, initials, kindLabel, locationLabel, safeUrl, useIsEmbed } from '@/components/guest/guestKit'

const loadForm = () => import('@/components/guest/BookingForm.vue')
const BookingForm = defineAsyncComponent(loadForm)
const loadConfirmation = () => import('@/components/guest/Confirmation.vue')
const Confirmation = defineAsyncComponent(loadConfirmation)

const route = useRoute()
const embed = useIsEmbed()
const p = route.params
const eventRef = computed(() => {
  const ev = String(p.event || '')
  if (p.team) return SLUG_RE.test(String(p.team)) && SLUG_RE.test(ev) ? `t/${p.team}/${ev}` : ''
  return SLUG_RE.test(String(p.host || '')) && SLUG_RE.test(ev) ? `h/${p.host}/${ev}` : ''
})
// Not found on a host's link offers that host's other meeting types (the same query, so an embed keeps its options).
const hostPage = computed(() => (!p.team && SLUG_RE.test(String(p.host || '')) ? { path: `${embed ? '/e' : ''}/${p.host}`, query: route.query } : undefined))

const bk = createBookingStore(eventRef.value || 'invalid', new URLSearchParams(window.location.search))
const times = ref<InstanceType<typeof SlotList> | null>(null)
const detailsOpen = ref(false)

const photo = computed(() => safeUrl(bk.owner?.photo))
const photoBroken = ref(false)
const pending = computed(() => !!bk.event?.requires_confirmation)
const weekStart = computed(() => weekStartIndex(boot.week_start))
/** "30 min, Jitsi video, Group": parts joined with a comma (ux spec 44 §0). */
const meta = computed(() =>
  [__('{0} min', [bk.event?.duration_minutes ?? 0]), locationLabel(bk.event?.location_type), kindLabel(bk.event?.kind)].filter(Boolean).join(', '),
)
const inlineState = computed(() => ['slottaken', 'emailcap', 'outside', 'toosoon'].includes(bk.state))
const calendarFailed = computed(() => bk.state === 'ready' && !!bk.monthError && !bk.monthLoaded && !bk.monthLoading && !bk.availableDays.length)
const noTimes = computed(() => bk.state === 'ready' && bk.monthLoaded && !bk.monthHasTimes)
const chosenLabel = computed(() => {
  if (!bk.start) return ''
  try {
    const d = new Intl.DateTimeFormat(pageLocale(), { weekday: 'long', day: 'numeric', month: 'long', timeZone: bk.tz }).format(new Date(bk.start))
    return `${d.replace(/,/g, '')}, ${bk.slotLabel(bk.start)}`
  } catch {
    return bk.slotLabel(bk.start)
  }
})
const conf = computed(() => bk.confirmation)
/** The summary is a side column (not a block on top) from w3, or from w2 on the confirmation. */
const side = computed(() => (conf.value ? 'w2' : 'w3'))
// T-51 (finish review, booking 2): from w3 the summary column is 17.5rem on every step (was 15rem on the times, so
// "Intro call (30 min)" wrapped); the 40 px come out of the month column, which had spare side space.
const grid = computed(() => {
  if (conf.value) return 'w2:grid-cols-[minmax(0,16rem)_minmax(0,1fr)] w3:grid-cols-[minmax(0,17.5rem)_minmax(0,1fr)]'
  if (bk.step === 'form' || inlineState.value) return 'w3:grid-cols-[minmax(0,17.5rem)_minmax(0,1fr)]'
  // R1-06 (design review 53 §6): the month column takes its seven 44 px cells and no more (24.25rem with its padding),
  // and the times column gets the rest, at least 15rem: about 20rem on the 64rem page, so "Times on Wednesday,
  // September 30" and the zone line with Change stay on one line each. The month wins when space is short.
  return 'w2:grid-cols-[minmax(0,24.25rem)_minmax(15rem,1fr)] w3:grid-cols-[minmax(0,17.5rem)_minmax(0,24.25rem)_minmax(15rem,1fr)]'
})

function fmtMonth(m?: string): string {
  if (!m) return ''
  try {
    return new Intl.DateTimeFormat(pageLocale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(m + '-01T12:00:00Z'))
  } catch {
    return m
  }
}
const monthName = computed(() => fmtMonth(bk.month))

/** Fetch the form (and later the confirmation) while the visitor looks at the times, so a tap opens it at once. */
function prefetch(load: () => Promise<unknown>) {
  const go = () => void load().catch(() => null)
  const idle = (window as unknown as { requestIdleCallback?: (f: () => void, o?: { timeout: number }) => number }).requestIdleCallback
  if (idle) idle(go, { timeout: 1500 })
  else setTimeout(go, 300)
}

onMounted(async () => {
  if (!eventRef.value) {
    bk.state = 'notfound'
    return
  }
  await bk.init()
  if (bk.state === 'ready') prefetch(loadForm)
})
watch(
  () => bk.event?.title,
  (t) => t && (document.title = pageTitleFor(t)),
)
watch(
  () => bk.step,
  (s) => s === 'form' && prefetch(loadConfirmation),
)

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
async function onDate(d: string | null) {
  bk.selectDate(d)
  await nextTick()
  // On a phone the times sit below the calendar: bring them into view and move focus there.
  if (!document.querySelector('.bp-w2')) {
    times.value?.el?.scrollIntoView?.({ behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start' })
  }
  times.value?.focus()
}
function onPick(iso: string) {
  // BookingForm moves the focus to its own heading when it mounts.
  bk.pickSlot(iso)
}
async function onBack() {
  const start = bk.start
  bk.back()
  await nextTick()
  const idx = bk.daySlots.findIndex((s) => s.start === start)
  const btns = document.querySelectorAll<HTMLElement>('[data-testid=slot]')
  ;(btns[idx] || btns[0] || times.value?.el)?.focus()
}
async function onOtherTimes() {
  bk.showOtherTimes()
  await nextTick()
  times.value?.focus()
}
async function onSubmit() {
  const ok = await bk.submit(String(boot.consent_text || '').trim())
  if (!ok) return
  await loadConfirmation().catch(() => null)
  for (let i = 0; i < 5; i++) {
    await nextTick()
    const h = document.getElementById('booked-heading')
    if (h) return h.focus()
  }
}
function retryInit() {
  void bk.init()
}
function retryMonth() {
  void bk.loadMonth(bk.month, true)
}
function onInlineAction() {
  if (bk.state === 'outside') bk.showFirstOpenDate()
  else void onOtherTimes()
}

// Escape inside an embedding frame asks the customer's page to close its popup overlay (embed.js ignores it for
// inline frames), but only when nothing in this page took the key first. Reka's popups (the zone list, a select,
// a dialog) close on Escape through a window listener that neither stops nor marks the event (Reka UI 2.12.0
// dist/DismissableLayer/DismissableLayer.js, onKeyStroke on the window), so the page checks, in the capture phase,
// before any of them reacts, whether one is open; the zone search row stops its own Escape. With a list open the
// first Escape closes the list only; the next one closes the popup.
let layerOpenAtKeydown = false
function layerOpen(): boolean {
  return openPopups.size > 0 || !!document.querySelector('[data-dismissable-layer]')
}
function onEscCapture(e: KeyboardEvent) {
  if (e.key === 'Escape') layerOpenAtKeydown = layerOpen()
}
function onEscKey(e: KeyboardEvent) {
  if (e.key !== 'Escape') return
  const taken = layerOpenAtKeydown || e.defaultPrevented
  layerOpenAtKeydown = false
  if (!taken && window.parent !== window) postToParent({ type: 'benchpress:close' })
}
onMounted(() => {
  window.addEventListener('keydown', onEscCapture, true)
  window.addEventListener('keydown', onEscKey)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onEscCapture, true)
  window.removeEventListener('keydown', onEscKey)
})
// Tell the embedding page a booking happened: uid and start time only, no personal data (R-EMB-04).
watch(
  () => conf.value?.booking?.uid,
  (uid) => {
    if (!uid || window.parent === window) return
    const start = conf.value?.booking?.start
    postToParent({ type: 'benchpress:booked', uid: String(uid), start: String(start || '') })
  },
)
</script>

<template>
  <GuestShell :noindex="!!bk.event?.noindex || !!conf" wide>
    <StateScreens v-if="bk.state === 'loading'" kind="loading" />
    <StateScreens v-else-if="bk.state === 'notfound'" kind="notfound" page :action-to="hostPage" />
    <StateScreens v-else-if="bk.state === 'error' || bk.state === 'ratelimited'" :kind="bk.state" page @action="retryInit" />

    <section
      v-else-if="bk.event && bk.owner"
      class="w2:overflow-hidden w2:rounded-surface w2:border w2:border-line w2:bg-paper-2"
      data-testid="booking-page"
    >
      <div class="grid" :class="grid">
        <!-- Who and what. A side column from w3 (w2 on the confirmation), else a block on top. -->
        <aside
          class="border-b border-line pb-5 w2:p-6"
          :class="side === 'w2' ? 'w2:border-b-0 w2:border-e' : 'w2:col-span-full w3:col-span-1 w3:border-b-0 w3:border-e'"
          data-testid="summary"
        >
          <div class="flex items-center gap-3">
            <img v-if="photo && !photoBroken" :src="photo" alt="" class="size-10 shrink-0 rounded-full border border-line object-cover" @error="photoBroken = true" />
            <span v-else class="flex size-10 shrink-0 items-center justify-center rounded-full bg-sunk text-sm font-semibold text-ink-2" aria-hidden="true">{{
              initials(bk.owner.name)
            }}</span>
            <p class="min-w-0 break-words text-sm text-ink-2" data-testid="owner-name">{{ bk.owner.name }}</p>
          </div>
          <h1 class="mt-3 break-words text-xl font-semibold text-ink" data-testid="event-title">{{ bk.event.title }}</h1>
          <p class="mt-1 text-sm tabular-nums text-ink-2" data-testid="event-meta">{{ meta }}</p>
          <p v-if="pending" class="mt-1 text-sm text-ink-2">{{ __('The host confirms each request.') }}</p>
          <p
            v-if="bk.step === 'form' && bk.start && !conf"
            class="mt-3 hidden items-start gap-2 text-sm font-semibold tabular-nums text-ink w3:flex"
            data-testid="chosen-time"
          >
            <span class="lucide-calendar-check mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ chosenLabel }}
          </p>
          <!-- data-testid "details": the description block, the job of aed3158's CollapsibleRoot (plan 8.2.4). -->
          <div v-if="bk.event.description" data-testid="details">
            <p class="mt-4 hidden whitespace-pre-line break-words text-sm text-ink-2" :class="side === 'w2' ? 'w2:block' : 'w3:block'">{{ bk.event.description }}</p>
            <div class="mt-1" :class="side === 'w2' ? 'w2:hidden' : 'w3:hidden'">
              <UiCollapsible
                v-model:open="detailsOpen"
                :label="__('About this meeting')"
                size="touch"
                data-testid="details-toggle"
                content-testid="details-text"
              >
                <p class="whitespace-pre-line break-words pb-2 text-sm text-ink-2">{{ bk.event.description }}</p>
              </UiCollapsible>
            </div>
          </div>
        </aside>

        <!-- Confirmation -->
        <div v-if="conf" class="min-w-0 py-6 w2:p-8">
          <Confirmation
            :booking="conf.booking"
            :tz="bk.tz"
            :hour12="bk.hour12"
            :email="conf.email"
            :ics="conf.ics"
            :manage-token="conf.manageToken"
            :pending-fallback="pending"
            mode="booked"
          />
        </div>

        <!-- Slot taken (with the next times of the same day), email cap, outside the window, too soon -->
        <div v-else-if="inlineState" class="min-w-0 py-5 w2:p-6">
          <StateScreens
            :kind="bk.state as 'slottaken' | 'emailcap' | 'outside' | 'toosoon'"
            :who="bk.owner.name"
            :earliest="fmtMonth(bk.event.first_month)"
            :latest="fmtMonth(bk.event.last_month)"
            :notice="bk.outside.notice"
            @action="onInlineAction"
          />
          <div v-if="bk.state === 'slottaken' && bk.date && bk.daySlots.length" class="mt-6 border-t border-line pt-5" data-testid="next-times">
            <SlotList
              ref="times"
              :date="bk.date"
              :slots="bk.daySlots"
              :tz="bk.tz"
              :hour12="bk.hour12"
              :label="bk.slotLabel"
              @pick="onPick"
            />
          </div>
        </div>

        <!-- Form -->
        <div v-else-if="bk.step === 'form' && bk.start" class="min-w-0 py-5 w2:p-6">
          <BookingForm :store="bk" @submit="onSubmit" @back="onBack" />
        </div>

        <!-- Month, then the times with the zone beside them -->
        <template v-else>
          <div class="min-w-0 py-5 w2:p-6">
            <StateScreens v-if="calendarFailed" :kind="bk.monthError === 'ratelimited' ? 'ratelimited' : 'error'" @action="retryMonth" />
            <template v-else>
              <SlotCalendar
                :date="bk.date"
                :month="bk.month"
                :available-days="bk.availableDays"
                :min-date="bk.minDate"
                :max-date="bk.maxDate"
                :tz="bk.tz"
                :week-start="weekStart"
                :loading="bk.monthLoading"
                @update:date="onDate"
                @update:month="(m: string) => bk.setMonth(m)"
              />
              <div v-if="noTimes" class="mt-4">
                <StateScreens kind="nomonth" :month="monthName" @action="bk.setMonth(addMonth(bk.month, 1))" />
              </div>
            </template>
          </div>
          <div class="min-w-0 border-t border-line py-5 w2:border-s w2:border-t-0 w2:p-6">
            <SlotList
              ref="times"
              :date="bk.date"
              :slots="bk.daySlots"
              :tz="bk.tz"
              :hour12="bk.hour12"
              :selected="bk.start"
              :label="bk.slotLabel"
              @pick="onPick"
            >
              <template #zone>
                <ZonePicker :tz="bk.tz" :hour12="bk.hour12" @update:tz="bk.setZone" @update:hour12="bk.setHour12" />
              </template>
            </SlotList>
          </div>
        </template>
      </div>
    </section>
  </GuestShell>
</template>
