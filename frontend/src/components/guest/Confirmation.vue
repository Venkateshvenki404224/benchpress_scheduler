<script setup lang="ts">
// The confirmation card (owner fe2, T-34): what, when (in the invitee's zone), with whom, where, the video link,
// Add to calendar (.ics download, Google, Outlook) and the Reschedule / Cancel links. Used after booking, after a
// reschedule and (mode "manage") as the top of the manage-booking page.
//   <Confirmation :booking="b" :tz="tz" :hour12="false" :email="e" :manage-token="t" :ics="ics" mode="booked" />
// A Pending booking says 'Waiting for confirmation' and has no calendar buttons and no .ics (nothing to add yet).
// The manage token is only ever placed in a link hash (/book/r#<token>), never in a path, a query or storage.
import { computed } from 'vue'
import { __ } from '@/i18n'
import { downloadIcs, formatTime, googleCalendarUrl, outlookCalendarUrl } from '@/guest/lib'
import { zoneText, type PublicBooking } from '@/stores/booking'
import { locationLabel, safeColor, safeUrl, useIsEmbed } from './guestKit'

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
  }>(),
  { email: '', manageToken: '', ics: '', mode: 'booked', pendingFallback: false },
)

const embed = useIsEmbed()
const pending = computed(() => props.booking.status === 'Pending' || props.pendingFallback)
const cancelled = computed(() => props.booking.status === 'Cancelled')
const when = computed(() => {
  const b = props.booking
  const day = new Intl.DateTimeFormat(undefined, { dateStyle: 'full', timeZone: props.tz }).format(new Date(b.start))
  return `${day}, ${formatTime(b.start, props.tz, props.hour12)} – ${formatTime(b.end, props.tz, props.hour12)}, ${zoneText(props.tz, b.start)}`
})
const who = computed(() => (props.booking.hosts || []).map((h) => h.display_name).filter(Boolean).join(', '))
const whoLabel = computed(() => ((props.booking.hosts || []).length > 1 ? __('Who') : __('With')))
const joinUrl = computed(() => safeUrl(props.booking.join_url))
const accent = computed(() => safeColor(props.booking.color))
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
  if (pending.value) return props.mode === 'manage' ? __('Waiting for confirmation') : __('Request sent')
  if (props.mode === 'rescheduled') return __('You are rescheduled')
  return props.mode === 'manage' ? __('Your booking') : __('You are booked')
})
const sub = computed(() => {
  if (cancelled.value) return ''
  const name = who.value || __('the host')
  if (pending.value) return __('Waiting for confirmation: you will get an email when {0} answers.', [name])
  if (props.mode === 'manage') return ''
  return props.email ? __('A confirmation is on its way to {0}.', [props.email]) : __('A confirmation is on its way to your inbox.')
})
const icon = computed(() => (cancelled.value ? 'lucide-calendar-x' : pending.value ? 'lucide-hourglass' : 'lucide-check'))
const tone = computed(() =>
  cancelled.value ? 'bg-bc-danger-bg text-bc-danger-ink' : pending.value ? 'bg-bc-warning-bg text-bc-warning-ink' : 'bg-bc-success-bg text-bc-success-ink',
)

function download() {
  if (props.ics) downloadIcs(props.ics, props.booking.event_title, props.booking.uid)
}
</script>

<template>
  <div class="mx-auto w-full max-w-[440px]" data-testid="confirmation">
    <div class="flex flex-col items-center text-center">
      <span class="flex size-14 items-center justify-center rounded-full" :class="tone" aria-hidden="true"><span class="size-7" :class="icon"></span></span>
      <h2 id="booked-heading" tabindex="-1" class="mt-4 text-bc-title text-ink focus:outline-none" data-testid="conf-heading">{{ heading }}</h2>
      <p v-if="sub" class="mt-1 text-bc-body-lg text-ink-muted" data-testid="conf-sub">{{ sub }}</p>
    </div>

    <dl class="mt-5 space-y-3 rounded-md border border-line p-4 text-sm" :style="accent ? { borderTopColor: accent, borderTopWidth: '3px' } : undefined">
      <div><dt class="font-semibold text-ink-muted">{{ __('What') }}</dt><dd class="text-ink" data-testid="conf-what">{{ booking.event_title }}</dd></div>
      <div><dt class="font-semibold text-ink-muted">{{ __('When') }}</dt><dd class="text-ink" data-testid="conf-when">{{ when }}</dd></div>
      <div v-if="who"><dt class="font-semibold text-ink-muted">{{ whoLabel }}</dt><dd class="text-ink" data-testid="conf-who">{{ who }}</dd></div>
      <div v-if="locationLabel(booking.location_type)">
        <dt class="font-semibold text-ink-muted">{{ __('Where') }}</dt>
        <dd class="text-ink">
          {{ locationLabel(booking.location_type) }}
          <a v-if="joinUrl && !cancelled" :href="joinUrl" target="_blank" rel="noopener noreferrer" class="btn btn-primary mt-2 min-h-11 w-full justify-center" data-testid="conf-join">{{ __('Join meeting') }}</a>
          <span v-else-if="booking.location_text" class="block break-words text-ink-muted">{{ booking.location_text }}</span>
          <span v-else-if="!cancelled" class="block text-ink-muted">{{ __('Link to follow in your email') }}</span>
        </dd>
      </div>
      <div v-if="booking.status !== 'Cancelled' && mode === 'manage'">
        <dt class="font-semibold text-ink-muted">{{ __('Status') }}</dt>
        <dd class="text-ink" data-testid="conf-status">{{ pending ? __('Waiting for confirmation') : __('Confirmed') }}</dd>
      </div>
    </dl>

    <section v-if="canCalendar" class="mt-4" aria-labelledby="add-cal" data-testid="conf-calendar">
      <h3 id="add-cal" class="text-sm font-semibold text-ink-muted">{{ __('Add to calendar') }}</h3>
      <div class="mt-2 grid gap-2 sm:grid-cols-3">
        <button v-if="ics" type="button" class="btn btn-outline min-h-11 justify-center" data-testid="conf-ics" @click="download">
          <span class="lucide-download size-4" aria-hidden="true"></span>{{ __('Download .ics') }}
        </button>
        <a :href="googleUrl" target="_blank" rel="noopener noreferrer" class="btn btn-outline min-h-11 justify-center" data-testid="conf-google">{{ __('Google Calendar') }}</a>
        <a :href="outlookUrl" target="_blank" rel="noopener noreferrer" class="btn btn-outline min-h-11 justify-center" data-testid="conf-outlook">{{ __('Outlook') }}</a>
      </div>
    </section>

    <slot name="actions">
      <template v-if="mode !== 'manage' && !cancelled">
        <p v-if="!manageLink" class="mt-4 text-center text-sm text-ink-muted" data-testid="conf-replay">{{ __('Your reschedule and cancel links are in your confirmation email.') }}</p>
        <div v-else class="mt-4 flex flex-wrap justify-center gap-x-4" data-testid="conf-links">
          <RouterLink :to="manageLink" class="btn btn-link min-h-11" data-testid="conf-reschedule">{{ __('Reschedule') }}</RouterLink>
          <RouterLink :to="manageLink" class="btn btn-link min-h-11" data-testid="conf-cancel">{{ __('Cancel booking') }}</RouterLink>
        </div>
      </template>
    </slot>
  </div>
</template>
