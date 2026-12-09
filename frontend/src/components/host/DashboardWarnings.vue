<script setup lang="ts">
// Dashboard warnings (R-05, R-06, R-14), most urgent first, from host.get_dashboard `warnings` and `alerts`.
// Everyone: email not set up, their own calendar to connect again, booking emails that failed (a host: their own
// bookings). Admins also: background jobs off or paused, other hosts' calendars, all failed booking emails.
// A demo site captures mail on purpose, so there the demo note replaces the email alarm.
// Email: Benchpress staff (System Manager, Administrator) get a button to Desk's new Email Account form; a Scheduler
// Admin cannot add one in this app, so they are told to write to their Benchpress contact (user guide, "Check that
// everything works"); a host asks the person who manages the site.
import { computed } from 'vue'
import { __, plural } from '@/i18n'

export interface DashboardAlerts {
  calendar_provider?: string
  calendars_to_reconnect?: { display_name: string; provider: string }[]
  mail_failed?: number
}

const props = defineProps<{ warnings: string[]; alerts?: DashboardAlerts; admin: boolean; demo: boolean; staff?: boolean }>()

/** Desk's form for a new outgoing Email Account (a full page load: Desk is not part of this app). */
const NEW_EMAIL_ACCOUNT_URL = '/app/email-account/new'

const has = (key: string) => props.warnings.includes(key)
const email = computed(() => has('email_not_set_up') && !props.demo)
const schedulerOff = computed(() => props.admin && has('scheduler_off'))
const schedulerPaused = computed(() => props.admin && !schedulerOff.value && has('scheduler_paused'))
const myCalendar = computed(() => (has('calendar_needs_reconnect') ? props.alerts?.calendar_provider || __('calendar') : ''))
const others = computed(() => (props.admin && has('calendars_need_reconnect') ? props.alerts?.calendars_to_reconnect || [] : []))
const failed = computed(() => (has('mail_failed') ? Number(props.alerts?.mail_failed || 0) : 0))
const othersText = computed(() => others.value.map((c) => `${c.display_name} (${c.provider})`).join(', '))
const any = computed(() => email.value || schedulerOff.value || schedulerPaused.value || !!myCalendar.value || others.value.length > 0 || failed.value > 0 || props.demo)
</script>

<template>
  <div v-if="any" class="grid gap-2" data-testid="dashboard-warnings">
    <div
      v-if="email"
      role="alert"
      class="flex items-start gap-3 rounded-md border border-bc-danger-line bg-bc-danger-bg p-4 text-sm text-bc-danger-ink"
      data-testid="email-banner"
    >
      <span class="lucide-mail-warning mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div class="min-w-0 flex-1">
        <p class="font-bold">{{ __('Email is not set up') }}</p>
        <p>
          {{ __('Confirmations and reminders cannot be sent until an outgoing email account is added.') }}
          <template v-if="staff">{{ ' ' }}{{ __('Add one in Desk and tick Default Outgoing; the waiting emails go out once it works.') }}</template>
          <template v-else-if="admin">{{ ' ' }}{{ __('Write to your Benchpress contact; the waiting emails go out once it works.') }}</template>
          <template v-else>{{ ' ' }}{{ __('Ask the person who manages this site.') }}</template>
        </p>
      </div>
      <a v-if="staff" :href="NEW_EMAIL_ACCOUNT_URL" class="btn btn-outline btn-sm shrink-0 max-lg:min-h-11" data-testid="email-banner-open">{{ __('Add email account') }}</a>
    </div>

    <div
      v-if="myCalendar"
      role="status"
      class="flex items-start gap-3 rounded-md border border-bc-warning-line bg-bc-warning-bg p-4 text-sm text-bc-warning-ink"
      data-testid="calendar-banner"
    >
      <span class="lucide-calendar-x mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div class="min-w-0 flex-1">
        <p class="font-bold">{{ __('Connect your {0} account again', [myCalendar]) }}</p>
        <p>{{ __('New bookings are not added to your calendar, and your busy times there are not checked, so people can book times when you are busy.') }}</p>
      </div>
      <RouterLink to="/integrations" class="btn btn-outline btn-sm shrink-0 max-lg:min-h-11" data-testid="calendar-banner-open">{{ __('Open Integrations') }}</RouterLink>
    </div>

    <div
      v-if="failed"
      role="status"
      class="flex items-start gap-3 rounded-md border border-bc-warning-line bg-bc-warning-bg p-4 text-sm text-bc-warning-ink"
      data-testid="mail-failed-banner"
    >
      <span class="lucide-mail-x mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div class="min-w-0 flex-1">
        <p class="font-bold">{{ plural(failed, '{0} booking email was not delivered', '{0} booking emails were not delivered') }}</p>
        <p v-if="admin">{{ __('In the last 7 days. The Activity log shows why; once the email account works, retry them there.') }}</p>
        <p v-else>{{ __('In the last 7 days, for your bookings. Ask the person who manages this site to check the email account.') }}</p>
      </div>
      <RouterLink v-if="admin" :to="{ path: '/integrations/log', query: { status: 'Failed' } }" class="btn btn-outline btn-sm shrink-0 max-lg:min-h-11" data-testid="mail-failed-open">{{ __('Open Activity log') }}</RouterLink>
    </div>

    <div
      v-if="others.length"
      role="status"
      class="flex items-start gap-3 rounded-md border border-bc-warning-line bg-bc-warning-bg p-4 text-sm text-bc-warning-ink"
      data-testid="calendars-banner"
    >
      <span class="lucide-calendar-x mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div class="min-w-0">
        <p class="font-bold">{{ plural(others.length, '{0} host must connect their calendar again', '{0} hosts must connect their calendar again') }}</p>
        <p>{{ othersText }}</p>
        <p>{{ __('Their new bookings are not added to their calendar and their busy times are not checked. Each of them got an email.') }}</p>
      </div>
    </div>

    <div
      v-if="schedulerOff || schedulerPaused"
      role="status"
      class="flex items-start gap-3 rounded-md border border-bc-warning-line bg-bc-warning-bg p-4 text-sm text-bc-warning-ink"
      data-testid="scheduler-banner"
    >
      <span class="lucide-clock-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div v-if="schedulerOff">
        <p class="font-bold">{{ __('Background jobs are off') }}</p>
        <p>{{ __('Reminders are not sent, unanswered requests do not expire and meetings are not marked done. Ask whoever runs the server to turn on the scheduler.') }}</p>
      </div>
      <div v-else>
        <p class="font-bold">{{ __('Background jobs are paused') }}</p>
        <p>{{ __('Reminders are not sent, unanswered requests do not expire and meetings are not marked done until they start again. Ask whoever runs the server to start them again.') }}</p>
      </div>
    </div>

    <div
      v-if="demo"
      role="status"
      class="flex items-center gap-3 rounded-md border border-bc-info-line bg-bc-info-bg px-4 py-2.5 text-sm text-bc-info-ink"
      data-testid="demo-note"
    >
      <span class="lucide-info size-4 shrink-0" aria-hidden="true"></span>
      {{ __('Demo mode: emails are captured, not sent.') }}
    </div>
  </div>
</template>
