<script setup lang="ts">
// /book/:host/:event and /book/team/:team/:event (and /book/e/... for the embed): the booking page.
// Summary (brand, host or team, title, duration, place) + calendar + time zone + times + form + confirmation.
// All data rules live in stores/booking.ts. Guest-safe: three rate limited calls (get_public_page, get_slots,
// create_booking), plain text only, no v-html.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { CollapsibleContent, CollapsibleRoot, CollapsibleTrigger } from 'reka-ui'
import { connection } from '@/stores/ui'
import { postToParent } from '@/lib/parent'
import { pageTitleFor } from '@/stores/branding'
import { addMonth, createBookingStore, weekStartIndex } from '@/stores/booking'
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
import SlotCalendar from '@/components/guest/SlotCalendar.vue'
import SlotList from '@/components/guest/SlotList.vue'
import ZonePicker from '@/components/guest/ZonePicker.vue'
import BookingForm from '@/components/guest/BookingForm.vue'
import Confirmation from '@/components/guest/Confirmation.vue'
import { SLUG_RE, initials, locationLabel, readableOn, safeColor, safeUrl } from '@/components/guest/guestKit'

const route = useRoute()
const p = route.params
const eventRef = computed(() => {
  const ev = String(p.event || '')
  if (p.team) return SLUG_RE.test(String(p.team)) && SLUG_RE.test(ev) ? `t/${p.team}/${ev}` : ''
  return SLUG_RE.test(String(p.host || '')) && SLUG_RE.test(ev) ? `h/${p.host}/${ev}` : ''
})

const bk = createBookingStore(eventRef.value || 'invalid', new URLSearchParams(window.location.search))
const times = ref<InstanceType<typeof SlotList> | null>(null)
const form = ref<InstanceType<typeof BookingForm> | null>(null)
const detailsOpen = ref(false)

const color = computed(() => safeColor(bk.event?.color) || '')
const photo = computed(() => safeUrl(bk.owner?.photo))
const pending = computed(() => !!bk.event?.requires_confirmation)
const weekStart = computed(() => weekStartIndex(boot.week_start))
const meta = computed(() => {
  const parts = [__('{0} min', [bk.event?.duration_minutes ?? 0])]
  const where = locationLabel(bk.event?.location_type)
  if (where) parts.push(where)
  return parts.join(' · ')
})
const inlineState = computed(() => ['slottaken', 'emailcap', 'outside', 'toosoon'].includes(bk.state))
const calendarFailed = computed(() => bk.state === 'ready' && !!bk.monthError && !bk.monthLoaded && !bk.monthLoading && !bk.availableDays.length)
const noTimes = computed(() => bk.state === 'ready' && bk.monthLoaded && !bk.monthHasTimes)
const chosenLabel = computed(() => {
  if (!bk.start) return ''
  try {
    const d = new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short', timeZone: bk.tz }).format(new Date(bk.start))
    return `${bk.slotLabel(bk.start)}, ${d.replace(/,/g, '')}`
  } catch {
    return bk.slotLabel(bk.start)
  }
})
const lastMonth = computed(() => bk.event?.last_month || '')

function fmtMonth(m?: string): string {
  if (!m) return ''
  try {
    return new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(m + '-01T12:00:00Z'))
  } catch {
    return m
  }
}

onMounted(async () => {
  if (!eventRef.value) {
    bk.state = 'notfound'
    return
  }
  await bk.init()
})
watch(
  () => bk.event?.title,
  (t) => t && (document.title = pageTitleFor(t)),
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
async function onPick(iso: string) {
  bk.pickSlot(iso)
  await nextTick()
  form.value?.focusFirst()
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
  if (ok) {
    await nextTick()
    document.getElementById('booked-heading')?.focus()
  } else if (bk.state === 'slottaken') {
    await nextTick()
  }
}
function retryInit() {
  void bk.init()
}
function retryMonth() {
  void bk.loadMonth(bk.month, true)
}

const conf = computed(() => bk.confirmation)
// Esc inside an embedding frame: ask the parent's popup overlay to close (embed.js ignores it for inline frames).
function onEscKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && window.parent !== window) postToParent({ type: 'benchpress:close' })
}
onMounted(() => window.addEventListener('keydown', onEscKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onEscKey))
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
    <StateScreens v-else-if="bk.state === 'notfound'" kind="notfound" />
    <StateScreens v-else-if="bk.state === 'error' || bk.state === 'ratelimited'" :kind="bk.state" @action="retryInit" />

    <section v-else-if="bk.event && bk.owner" class="mx-auto w-full max-w-[960px]" data-testid="booking-page">
      <div class="panel relative overflow-hidden p-0">
        <div class="h-1 w-full bg-primary" aria-hidden="true"></div>
        <div
          class="grid gap-0"
          :class="
            conf
              ? 'w2:grid-cols-[minmax(0,260px)_minmax(0,1fr)]'
              : bk.step === 'form' || inlineState
                ? 'w3:grid-cols-[250px_minmax(0,1fr)]'
                : 'w2:grid-cols-[minmax(0,1fr)_210px] w3:grid-cols-[240px_minmax(0,1fr)_220px]'
          "
        >
          <!-- Summary: full on desktop, one line plus Details on a phone -->
          <aside
            class="border-b border-line p-4 sm:p-5"
            :class="conf ? 'w2:border-b-0 w2:border-r' : 'w2:col-span-full w3:col-span-1 w3:border-b-0 w3:border-r'"
            data-testid="summary"
          >
            <div class="hidden" :class="conf ? 'w2:block' : 'w3:block'">
              <div class="flex items-center gap-3">
                <img v-if="photo" :src="photo" alt="" class="size-11 rounded-full object-cover ring-2 ring-primary-light" />
                <span v-else class="flex size-11 items-center justify-center rounded-full bg-primary text-sm font-bold text-primary-fg ring-2 ring-primary-light" aria-hidden="true">{{ initials(bk.owner.name) }}</span>
                <p class="min-w-0 break-words text-sm font-semibold text-ink-muted">{{ bk.owner.name }}</p>
              </div>
              <h1 class="mt-4 flex items-start gap-2 break-words text-bc-title text-ink">
                <span v-if="color" class="mt-2 size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: color }" aria-hidden="true"></span>
                <span data-testid="event-title">{{ bk.event.title }}</span>
              </h1>
              <ul class="mt-3 space-y-2 text-sm text-ink-muted" role="list">
                <li class="flex items-center gap-2"><span class="lucide-clock size-4 shrink-0" aria-hidden="true"></span>{{ __('{0} min', [bk.event.duration_minutes]) }}</li>
                <li v-if="locationLabel(bk.event.location_type)" class="flex items-center gap-2"><span class="lucide-video size-4 shrink-0" aria-hidden="true"></span>{{ locationLabel(bk.event.location_type) }}</li>
                <li v-if="bk.step === 'form' && bk.start && !conf" class="flex items-center gap-2 font-semibold text-ink" data-testid="chosen-time"><span class="lucide-calendar-check size-4 shrink-0" aria-hidden="true"></span>{{ chosenLabel }}</li>
              </ul>
              <p v-if="pending" class="mt-3 text-sm text-ink-muted">{{ __('The host will confirm your request.') }}</p>
              <p v-if="bk.event.description" class="mt-4 line-clamp-6 whitespace-pre-line break-words text-sm text-ink-muted">{{ bk.event.description }}</p>
            </div>
            <div :class="conf ? 'w2:hidden' : 'w3:hidden'">
              <p class="break-words text-sm font-semibold text-ink-muted">{{ bk.owner.name }}</p>
              <div class="mt-1 flex items-start gap-2">
                <span class="mt-2 size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: color || 'rgb(var(--bc-brand))' }" aria-hidden="true"></span>
                <h1 class="min-w-0 flex-1 break-words text-bc-title text-ink">{{ bk.event.title }}</h1>
              </div>
              <p class="mt-1 text-sm text-ink-muted">{{ meta }}</p>
              <p v-if="pending" class="mt-1 text-sm text-ink-muted">{{ __('The host will confirm your request.') }}</p>
              <CollapsibleRoot v-if="bk.event.description" v-model:open="detailsOpen" data-testid="details">
                <CollapsibleTrigger class="btn btn-link -ml-1 min-h-11 gap-1 px-1" data-testid="details-toggle">
                  {{ __('Details') }}<span :class="detailsOpen ? 'lucide-chevron-up' : 'lucide-chevron-down'" class="size-4" aria-hidden="true"></span>
                </CollapsibleTrigger>
                <CollapsibleContent>
                  <p class="whitespace-pre-line break-words pb-2 text-sm text-ink-muted" data-testid="details-text">{{ bk.event.description }}</p>
                </CollapsibleContent>
              </CollapsibleRoot>
            </div>
          </aside>

          <!-- Confirmation (components/guest/Confirmation.vue, T-34) -->
          <div v-if="conf" class="w-full min-w-0 p-4 sm:p-6 w2:py-8">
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

          <!-- Slot taken, email cap, outside window, too soon -->
          <div v-else-if="inlineState" class="p-4 sm:p-6">
            <StateScreens
              :kind="bk.state as any"
              :who="bk.owner.name"
              :earliest="fmtMonth(bk.event.first_month)"
              :latest="fmtMonth(lastMonth)"
              :notice="bk.outside.notice"
              @action="bk.state === 'outside' ? bk.showFirstOpenDate() : onOtherTimes()"
            />
          </div>

          <!-- Form -->
          <div v-else-if="bk.step === 'form' && bk.start" class="p-4 sm:p-6">
            <BookingForm ref="form" :store="bk" @submit="onSubmit" @back="onBack" />
          </div>

          <!-- Calendar, zone, times -->
          <template v-else>
            <div class="min-w-0 p-4 sm:p-5">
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
                <div v-if="noTimes" class="mt-2 rounded-md bg-subtle">
                  <StateScreens kind="nomonth" @action="bk.setMonth(addMonth(bk.month, 1))" />
                </div>
                <div class="mt-4 border-t border-line pt-3">
                  <ZonePicker :tz="bk.tz" :hour12="bk.hour12" @update:tz="bk.setZone" @update:hour12="bk.setHour12" />
                </div>
              </template>
            </div>
            <div class="min-w-0 border-t border-line p-4 sm:p-5 w2:border-l w2:border-t-0">
              <SlotList
                ref="times"
                :date="bk.date"
                :slots="bk.daySlots"
                :tz="bk.tz"
                :hour12="bk.hour12"
                :selected="bk.start"
                :label="bk.slotLabel"
                @pick="onPick"
              />
            </div>
          </template>
        </div>
      </div>
      <span class="sr-only" aria-live="polite">{{ connection.offline ? __('You are offline') : '' }}</span>
    </section>
  </GuestShell>
</template>
