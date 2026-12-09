<script setup lang="ts">
// Site health for admins (R-05, R-06, R-14), from admin.get_health: outgoing email, background jobs (the Frappe
// scheduler), booking emails that failed or still wait for the mail server, hosts whose calendar must be
// connected again, and the address used in emailed links (the site's host_name). Read only; a failing check says
// what to do. A Scheduler Admin gets plain words; the setting name and the bench command are for Benchpress staff
// (System Manager) only.
import { computed, onMounted, ref } from 'vue'
import { __, plural } from '@/i18n'
import { api } from '@/api'
import { isSystemManager } from '@/stores/session'

export interface Health {
  email_ready: boolean
  scheduler_enabled: boolean
  scheduler_paused?: boolean // switched on but held (pause_scheduler or maintenance mode): nothing runs either
  mail_failed_7d: number
  mail_waiting: number
  calendars_to_reconnect: { host?: string; display_name: string; provider: string }[]
  queued_jobs: number
  failed_jobs_24h: number
  demo_mode: boolean
  host_name_set?: boolean
  link_base_url?: string
}
interface Check {
  key: string
  ok: boolean
  title: string
  detail: string
}

const health = ref<Health | null>(null)
const failed = ref(false)
const staff = isSystemManager()

async function load() {
  failed.value = false
  try {
    health.value = await api.get<Health>('admin.get_health')
  } catch {
    failed.value = true
  }
}
onMounted(load)

const checks = computed<Check[]>(() => {
  const h = health.value
  if (!h) return []
  const calendars = h.calendars_to_reconnect || []
  return [
    {
      key: 'email',
      ok: h.email_ready || h.demo_mode,
      title: h.demo_mode ? __('Email: demo mode, emails are captured') : h.email_ready ? __('Email is set up') : __('Email is not set up'),
      detail:
        h.email_ready || h.demo_mode
          ? ''
          : staff
            ? __('No confirmation or reminder can be sent. Add an outgoing email account in Desk (Email Account, tick Default Outgoing); the waiting emails go out once it works.')
            : __('No confirmation or reminder can be sent. Write to your Benchpress contact; the waiting emails go out once it works.'),
    },
    {
      key: 'scheduler',
      ok: h.scheduler_enabled && !h.scheduler_paused,
      title: !h.scheduler_enabled
        ? __('Background jobs are off')
        : h.scheduler_paused
          ? __('Background jobs are paused')
          : __('Background jobs are running'),
      detail: !h.scheduler_enabled
        ? __('Reminders are not sent, unanswered requests do not expire and meetings are not marked done. Ask whoever runs the server to turn on the scheduler.')
        : h.scheduler_paused
          ? __('Reminders are not sent, unanswered requests do not expire and meetings are not marked done until they start again. Ask whoever runs the server to start them again.')
          : '',
    },
    {
      key: 'mail',
      ok: !h.mail_failed_7d && !h.mail_waiting,
      title: h.mail_failed_7d
        ? plural(h.mail_failed_7d, '{0} booking email was not delivered in the last 7 days', '{0} booking emails were not delivered in the last 7 days')
        : h.mail_waiting
          ? plural(h.mail_waiting, '{0} booking email has waited more than an hour', '{0} booking emails have waited more than an hour')
          : __('Booking emails are delivered'),
      detail: h.mail_failed_7d
        ? __('The Activity log shows why. Once the email account works, retry them there.')
        : h.mail_waiting
          ? __('They are with the email server but not sent yet. Check that background jobs run and the email server answers.')
          : '',
    },
    {
      key: 'calendars',
      ok: !calendars.length,
      title: calendars.length
        ? plural(calendars.length, '{0} host must connect their calendar again', '{0} hosts must connect their calendar again')
        : __('Calendar connections work'),
      detail: calendars.length ? calendars.map((c) => `${c.display_name} (${c.provider})`).join(', ') : '',
    },
    {
      key: 'links',
      ok: h.host_name_set !== false,
      title:
        h.host_name_set === false
          ? staff
            ? __('Links in emails use {0} because the site has no host_name', [h.link_base_url || ''])
            : __('Links in emails point to {0}.', [h.link_base_url || ''])
          : h.link_base_url
            ? __('Links in emails use {0}', [h.link_base_url])
            : __('Links in emails use the site address'),
      detail:
        h.host_name_set === false
          ? staff
            ? __('Booking, reschedule and cancel links in emails start with this address. Ask whoever runs the server to set host_name to the address people open, for example: bench --site your-site set-config host_name https://book.example.com')
            : __("Ask your Benchpress contact to set the site's web address.")
          : '',
    },
  ]
})
const problems = computed(() => checks.value.filter((c) => !c.ok).length)
</script>

<template>
  <section class="panel" :aria-label="__('Health')" data-testid="health-panel">
    <div class="panel-header">
      <h2 class="panel-title">{{ __('Health') }}</h2>
      <span v-if="health" class="badge" :class="problems ? 'bg-bc-warning-bg text-bc-warning-ink' : 'bg-bc-success-bg text-bc-success-ink'" data-testid="health-summary">
        {{ problems ? plural(problems, '{0} problem', '{0} problems') : __('All good') }}
      </span>
    </div>
    <div class="panel-body !py-1">
      <p v-if="failed" class="py-3 text-sm text-ink-muted" data-testid="health-error">
        {{ __('Could not load the health checks.') }}
        <button type="button" class="btn btn-link btn-sm" @click="load">{{ __('Try again') }}</button>
      </p>
      <p v-else-if="!health" class="py-3 text-sm text-ink-muted">{{ __('Loading…') }}</p>
      <ul v-else class="divide-y divide-line">
        <li v-for="c in checks" :key="c.key" class="flex items-start gap-3 py-2.5" :data-testid="'health-' + c.key" :data-ok="c.ok ? '1' : '0'">
          <span
            class="mt-0.5 size-4 shrink-0"
            :class="c.ok ? 'lucide-circle-check text-bc-success-ink' : 'lucide-triangle-alert text-bc-warning-ink'"
            aria-hidden="true"
          ></span>
          <div class="min-w-0 flex-1 text-sm">
            <p class="font-semibold text-ink">{{ c.title }}</p>
            <p v-if="c.detail" class="text-ink-muted">{{ c.detail }}</p>
          </div>
          <RouterLink
            v-if="c.key === 'mail' && health?.mail_failed_7d"
            :to="{ path: '/integrations/log', query: { status: 'Failed' } }"
            class="btn btn-outline btn-sm shrink-0 max-lg:min-h-11"
            data-testid="health-open-log"
          >{{ __('Open Activity log') }}</RouterLink>
        </li>
      </ul>
    </div>
  </section>
</template>
