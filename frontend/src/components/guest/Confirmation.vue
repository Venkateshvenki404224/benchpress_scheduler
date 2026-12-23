<script setup lang="ts">
// The confirmation (owner fe2, T-31; ux spec 44 §4.1 item 6): what, when (in the invitee's zone, with the zone
// named), with whom, where with the join link, Add to calendar (.ics download, Google, Outlook) and the manage
// sentence. Used after booking, after a reschedule and (mode "manage") as the top of the manage-booking page.
//   <Confirmation :booking="b" :tz="tz" :hour12="false" :email="e" :manage-token="t" :ics="ics" mode="booked" />
// A Pending booking says so and has no calendar buttons and no .ics (nothing to add yet). Kit only: UiButton for
// every button and button-like link, UiLink for the links in the sentence. "Join meeting" is the one primary
// button; the calendar links are one row of quiet buttons (T-51). The block starts at its container's edge (no
// centring), so its text lines up with the card's content edge.
// The manage token is only ever placed in a link hash (/book/r#<token>), never in a path, a query or storage.
import { computed } from 'vue'
import { __, pageLocale } from '@/i18n'
import { UiButton, UiLink } from '@/components/ui'
import { downloadIcs, formatTime, googleCalendarUrl, outlookCalendarUrl } from '@/guest/lib'
import { zoneText, type PublicBooking } from '@/stores/booking'
import { locationLabel, safeUrl, useIsEmbed } from './guestKit'

const props = withDefaults(
  defineProps<{
    booking: PublicBooking
    tz: string
    hour12: boolean
    email?: string
    manageToken?: string
    ics?: string
    mode?: 'booked' | 'rescheduled' | 'manage'
    /** True when the event type needs the host's OK, even if the answer has no status yet. */
    pendingFallback?: boolean
    /** Heading level: 1 where the confirmation is the page's main heading (the manage page, T-32). */
    level?: 1 | 2
  }>(),
  { email: '', manageToken: '', ics: '', mode: 'booked', pendingFallback: false, level: 2 },
)

const embed = useIsEmbed()
const pending = computed(() => props.booking.status === 'Pending' || props.pendingFallback)
const cancelled = computed(() => props.booking.status === 'Cancelled')
// "Thursday 17 December 2026, 9:00 to 9:15 am, Asia/Kolkata (GMT+5:30)": no dash, the zone always named.
const when = computed(() => {
  const b = props.booking
  try {
    const day = new Intl.DateTimeFormat(pageLocale(), { dateStyle: 'full', timeZone: props.tz }).format(new Date(b.start))
    const range = __('{0} to {1}', [formatTime(b.start, props.tz, props.hour12, pageLocale()), formatTime(b.end, props.tz, props.hour12, pageLocale())])
    return `${day}, ${range}, ${zoneText(props.tz, b.start)}`
  } catch {
    return b.start
  }
})
const who = computed(() => (props.booking.hosts || []).map((h) => h.display_name).filter(Boolean).join(', '))
const whoLabel = computed(() => ((props.booking.hosts || []).length > 1 ? __('Who') : __('With')))
const joinUrl = computed(() => safeUrl(props.booking.join_url))
const manageLink = computed(() => (props.manageToken ? { path: `${embed ? '/e' : ''}/r`, hash: '#' + props.manageToken } : null))
const canCalendar = computed(() => !pending.value && !cancelled.value && props.booking.status === 'Confirmed')
const calEvent = computed(() => ({
  title: props.booking.event_title,
  start: props.booking.start,
  end: props.booking.end,
  location: joinUrl.value || props.booking.location_text || '',
  details: joinUrl.value ? __('Join: {0}', [joinUrl.value]) : '',
}))
const googleUrl = computed(() => googleCalendarUrl(calEvent.value))
const outlookUrl = computed(() => outlookCalendarUrl(calEvent.value))

const heading = computed(() => {
  if (cancelled.value) return __('This booking is cancelled')
  if (pending.value) return props.mode === 'manage' ? __('Your request') : props.mode === 'rescheduled' ? __('Request moved') : __('Request sent')
  if (props.mode === 'rescheduled') return __('You are rescheduled')
  return props.mode === 'manage' ? __('Your booking') : __('You are booked')
})
const sub = computed(() => {
  if (cancelled.value) return props.mode === 'manage' ? __('{0} is told, and the time is free for someone else.', [who.value || __('The host')]) : ''
  const name = who.value || __('the host')
  if (pending.value) return __('You get an email when {0} answers.', [name])
  if (props.mode === 'manage') return ''
  if (props.mode === 'rescheduled') {
    return props.email ? __('A new confirmation is on its way to {0}.', [props.email]) : __('A new confirmation is on its way to your inbox.')
  }
  return props.email ? __('A confirmation is on its way to {0}.', [props.email]) : __('A confirmation is on its way to your inbox.')
})
// The icon repeats the heading's meaning; the words carry it (never colour alone).
const icon = computed(() => (cancelled.value ? 'lucide-calendar-x text-danger' : pending.value ? 'lucide-hourglass text-warn' : 'lucide-circle-check text-ok'))

// "Need to change it? {0} or {1}." with the two links in place of the placeholders, in the order the words give.
const manageParts = computed(() => {
  const text = __('Need to change it? {0} or {1}.')
  return text.split(/(\{[01]\})/).filter(Boolean)
})

function download() {
  if (props.ics) downloadIcs(props.ics, props.booking.event_title, props.booking.uid)
}
</script>

<template>
  <div class="w-full max-w-md" data-testid="confirmation">
    <div class="flex items-start gap-3">
      <span class="mt-1 size-6 shrink-0" :class="icon" aria-hidden="true"></span>
      <div class="min-w-0">
        <component :is="level === 1 ? 'h1' : 'h2'" id="booked-heading" tabindex="-1" class="text-xl font-semibold text-ink focus:outline-none" data-testid="conf-heading">{{
          heading
        }}</component>
        <p v-if="sub" class="mt-1 break-words text-md text-ink-2" data-testid="conf-sub">{{ sub }}</p>
      </div>
    </div>

    <dl class="mt-6 flex flex-col gap-3 border-t border-line pt-4 text-md">
      <div>
        <dt class="text-sm text-ink-2">{{ __('What') }}</dt>
        <dd class="break-words font-semibold text-ink" data-testid="conf-what">{{ booking.event_title }}</dd>
      </div>
      <div>
        <dt class="text-sm text-ink-2">{{ __('When') }}</dt>
        <dd class="tabular-nums text-ink" data-testid="conf-when">{{ when }}</dd>
      </div>
      <div v-if="who">
        <dt class="text-sm text-ink-2">{{ whoLabel }}</dt>
        <dd class="break-words text-ink" data-testid="conf-who">{{ who }}</dd>
      </div>
      <div v-if="locationLabel(booking.location_type)">
        <dt class="text-sm text-ink-2">{{ __('Where') }}</dt>
        <dd class="text-ink">
          {{ locationLabel(booking.location_type) }}
          <span v-if="!(joinUrl && !cancelled) && booking.location_text" class="block break-words text-ink-2">{{ booking.location_text }}</span>
          <span v-else-if="!joinUrl && !cancelled" class="block text-ink-2">{{ __('Link to follow in your email') }}</span>
        </dd>
      </div>
      <!-- A request (pending) says where it stands on every view; a confirmed booking only on the manage page. -->
      <div v-if="!cancelled && (mode === 'manage' || pending)">
        <dt class="text-sm text-ink-2">{{ __('Status') }}</dt>
        <dd class="text-ink" data-testid="conf-status">{{ pending ? __('Waiting for confirmation') : __('Confirmed') }}</dd>
      </div>
    </dl>

    <UiButton
      v-if="joinUrl && !cancelled"
      :href="joinUrl"
      target="_blank"
      rel="noopener noreferrer"
      variant="primary"
      size="touch"
      class="mt-4 w-full"
      icon="lucide-video"
      data-testid="conf-join"
      >{{ __('Join meeting') }}<span class="visually-hidden">{{ ' ' + __('(opens in a new tab)') }}</span></UiButton
    >

    <!-- R1-08: the file button says what it is for ("Apple or other calendar"), not the file extension.
         T-51 (finish review, booking 4): the calendar links are one quiet row, so "Join meeting" stays the one
         filled button and Reschedule/Cancel stay the pair below; the row wraps on a phone. -->
    <section v-if="canCalendar" class="mt-6" aria-labelledby="add-cal" data-testid="conf-calendar">
      <h3 id="add-cal" class="text-sm font-semibold text-ink">{{ __('Add to calendar') }}</h3>
      <div class="-ms-4 mt-1 flex flex-wrap items-center">
        <UiButton v-if="ics" variant="quiet" size="touch" icon="lucide-download" data-testid="conf-ics" @click="download"
          >{{ __('Apple or other calendar') }}<span class="visually-hidden">{{ ' ' + __('(downloads a calendar file)') }}</span></UiButton
        >
        <UiButton :href="googleUrl" target="_blank" rel="noopener noreferrer" variant="quiet" size="touch" data-testid="conf-google"
          >{{ __('Google Calendar') }}<span class="visually-hidden">{{ ' ' + __('(opens in a new tab)') }}</span></UiButton
        >
        <UiButton :href="outlookUrl" target="_blank" rel="noopener noreferrer" variant="quiet" size="touch" data-testid="conf-outlook"
          >{{ __('Outlook') }}<span class="visually-hidden">{{ ' ' + __('(opens in a new tab)') }}</span></UiButton
        >
      </div>
    </section>

    <slot name="actions">
      <template v-if="mode !== 'manage' && !cancelled">
        <p v-if="!manageLink" class="mt-6 text-sm text-ink-2" data-testid="conf-replay">{{ __('Your reschedule and cancel links are in your confirmation email.') }}</p>
        <p v-else class="mt-6 text-md text-ink-2" data-testid="conf-links">
          <template v-for="(part, i) in manageParts" :key="i">
            <UiLink v-if="part === '{0}'" :to="manageLink" standalone data-testid="conf-reschedule">{{ __('Reschedule') }}</UiLink>
            <UiLink v-else-if="part === '{1}'" :to="manageLink" standalone data-testid="conf-cancel">{{ __('cancel the booking') }}</UiLink>
            <template v-else>{{ part }}</template>
          </template>
        </p>
      </template>
    </slot>
  </div>
</template>
