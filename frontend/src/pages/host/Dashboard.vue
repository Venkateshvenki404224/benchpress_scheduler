<script setup lang="ts">
// Dashboard (plan 40 §4.1, design notes 4.2). One get_dashboard call; Accept / Decline act on pending requests and
// reload. Copy link puts the full URL (origin + the server's path) on the clipboard.
import { computed, ref } from 'vue'
import { createResource } from 'frappe-ui'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import UiDialog from '@/components/ui/UiDialog.vue'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import OnboardingChecklist from '@/components/host/OnboardingChecklist.vue'
import BookingMiniList, { type BookingRow } from '@/components/host/BookingMiniList.vue'
import { __, plural } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { session } from '@/stores/session'
import { localDay } from '@/lib/when'

interface EventTypeLite {
  name: string
  title: string
  color: string
  url: string
}
interface DashboardData {
  checklist: { key: string; done: boolean }[]
  today: BookingRow[]
  upcoming: BookingRow[]
  pending: BookingRow[]
  counts: { d7: number; d30: number }
  event_types: EventTypeLite[]
  warnings: string[]
}

// The tiles count meetings held (the Reports "Meetings held" rule). The 7 day tile opens Reports on the same days:
// today and the six days before it, in the host's zone.
const last7 = (() => {
  const to = localDay(new Date().toISOString())
  const from = new Date(to + 'T12:00:00Z')
  from.setUTCDate(from.getUTCDate() - 6)
  return { period: 'custom', from: from.toISOString().slice(0, 10), to }
})()

const dash = createResource<DashboardData>({ url: 'host.get_dashboard', method: 'GET', auto: true })
const data = computed(() => dash.data)
const loading = computed(() => dash.loading && !dash.data)
// One banner at a time. A demo site captures mail on purpose, so the demo note replaces the email alarm.
const emailWarning = computed(() => !!data.value?.warnings?.includes('email_not_set_up') && !session.demoMode)
const hasBanner = computed(() => emailWarning.value || session.demoMode)

const fullUrl = (path: string) => (/^https?:\/\//.test(path) ? path : window.location.origin + path)

async function copy(path: string) {
  const url = fullUrl(path)
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(url)
    else throw new Error('no clipboard')
  } catch {
    // Fallback for non-secure contexts: a temporary textarea and execCommand.
    const ta = document.createElement('textarea')
    ta.value = url
    ta.setAttribute('readonly', '')
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    ta.remove()
    if (!ok) {
      toast.error(__('Could not copy. Select the link and copy it yourself.'))
      return
    }
  }
  toast.success(__('Link copied'))
}
const copyFirst = () => {
  const first = data.value?.event_types?.[0]
  if (first) copy(first.url)
  else toast.info(__('Create an event type first.'))
}

// Accept / Decline
const busy = ref<string | null>(null)
async function accept(r: BookingRow) {
  busy.value = r.uid
  try {
    await api.post('host.accept_booking', { uid: r.uid })
    toast.success(__('Booking accepted'))
    dash.reload()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
const declining = ref<BookingRow | null>(null)
const reason = ref('')
async function confirmDecline() {
  const r = declining.value
  if (!r) return
  busy.value = r.uid
  try {
    await api.post('host.decline_booking', { uid: r.uid, reason: reason.value.trim() })
    toast.success(__('Booking declined'))
    declining.value = null
    reason.value = ''
    dash.reload()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <PageHeader :title="__('Dashboard')" :subtitle="__('Hello, {0}', [session.fullName])" />

  <div v-if="loading" class="grid gap-4" data-testid="dashboard-loading">
    <StateMessage state="loading" :rows="4" />
  </div>
  <StateMessage v-else-if="dash.error && !data" state="error" :error="dash.error" data-testid="dashboard-error" @retry="dash.reload()" />

  <div v-else-if="data" class="grid grid-cols-1 gap-4" data-testid="dashboard">
    <OnboardingChecklist :items="data.checklist" :quiet="hasBanner" @copy-link="copyFirst" />

    <div v-if="emailWarning || session.demoMode" class="grid gap-2">
      <div
        v-if="emailWarning"
        role="alert"
        class="flex items-start gap-3 rounded-md border border-bc-danger-line bg-bc-danger-bg p-4 text-sm text-bc-danger-ink"
        data-testid="email-banner"
      >
        <span class="lucide-mail-warning mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
        <div>
          <p class="font-bold">{{ __('Email is not set up') }}</p>
          <p>
            {{ __('Confirmations and reminders cannot be sent until an admin adds an outgoing email account.') }}
            <template v-if="!session.isAdmin">{{ ' ' }}{{ __('Ask the person who manages this site.') }}</template>
          </p>
        </div>
      </div>
      <div
        v-if="session.demoMode"
        role="status"
        class="flex items-center gap-3 rounded-md border border-bc-info-line bg-bc-info-bg px-4 py-2.5 text-sm text-bc-info-ink"
        data-testid="demo-note"
      >
        <span class="lucide-info size-4 shrink-0" aria-hidden="true"></span>
        {{ __('Demo mode: emails are captured, not sent.') }}
      </div>
    </div>

    <!-- Tiles first below 1024 px, right column at 1366 px. -->
    <div class="grid grid-cols-1 gap-4 lg:grid-cols-12">
      <div class="grid min-w-0 grid-cols-1 content-start gap-4 lg:order-2 lg:col-span-4">
        <div class="panel panel-body grid grid-cols-2 divide-x divide-line !px-0" data-testid="counts">
          <RouterLink :to="{ path: '/reports', query: last7 }" class="block px-5 hover:bg-subtle/60 focus-visible:shadow-bc-focus focus-visible:outline-none" data-testid="count-d7">
            <p class="text-xs font-semibold text-ink-faint">{{ __('Last 7 days') }}</p>
            <p class="mt-1 text-2xl font-bold tabular-nums text-ink">{{ data.counts.d7 }}</p>
            <p class="text-xs text-ink-muted" data-testid="count-d7-label">{{ plural(data.counts.d7, 'meeting held', 'meetings held') }}</p>
          </RouterLink>
          <RouterLink :to="{ path: '/reports', query: { period: 'last_30' } }" class="block px-5 hover:bg-subtle/60 focus-visible:shadow-bc-focus focus-visible:outline-none" data-testid="count-d30">
            <p class="text-xs font-semibold text-ink-faint">{{ __('Last 30 days') }}</p>
            <p class="mt-1 text-2xl font-bold tabular-nums text-ink">{{ data.counts.d30 }}</p>
            <p class="text-xs text-ink-muted" data-testid="count-d30-label">{{ plural(data.counts.d30, 'meeting held', 'meetings held') }}</p>
          </RouterLink>
        </div>

        <section class="panel" :aria-label="__('Event types')" data-testid="event-types">
          <div class="panel-header"><h2 class="panel-title">{{ __('Event types') }}</h2></div>
          <ul v-if="data.event_types.length" class="panel-body divide-y divide-line !py-1">
            <li v-for="et in data.event_types" :key="et.name" class="flex items-center gap-2 py-2">
              <span class="size-2.5 shrink-0 rounded-full" :style="{ backgroundColor: et.color }" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 truncate text-sm font-semibold text-ink">{{ et.title }}</span>
              <button type="button" class="btn btn-ghost btn-sm" :data-testid="'copy-' + et.name" @click="copy(et.url)">
                <span class="lucide-copy size-4" aria-hidden="true"></span>{{ __('Copy link') }}
              </button>
            </li>
          </ul>
          <UiEmptyState
            v-else
            :panel="false"
            icon="lucide-calendar-plus"
            :title="__('Create your first event type')"
            data-testid="event-types-empty"
          >
            {{ __('An event type is a kind of meeting people can book, like a 30 minute intro call.') }}
            <template #actions>
              <RouterLink to="/event-types" class="btn btn-primary">{{ __('Create event type') }}</RouterLink>
            </template>
          </UiEmptyState>
        </section>
      </div>

      <div class="grid min-w-0 grid-cols-1 content-start gap-4 lg:order-1 lg:col-span-8">
        <section v-if="data.pending.length" class="panel" :aria-label="__('Pending requests')" data-testid="pending">
          <div class="panel-header">
            <h2 class="panel-title">{{ __('Pending requests') }}</h2>
            <span class="badge badge-soft-primary">{{ data.pending.length }}</span>
          </div>
          <div class="panel-body !py-1">
            <BookingMiniList :rows="data.pending" show-date pending :busy-uid="busy" @accept="accept" @decline="(r) => ((declining = r), (reason = ''))" />
          </div>
        </section>

        <section class="panel" :aria-label="__('Today')" data-testid="today">
          <div class="panel-header"><h2 class="panel-title">{{ __('Today') }}</h2></div>
          <div class="panel-body !py-1">
            <p v-if="!data.today.length" class="py-4 text-sm text-ink-muted">{{ __('Nothing today') }}</p>
            <BookingMiniList v-else :rows="data.today" />
          </div>
        </section>

        <section class="panel" :aria-label="__('Upcoming')" data-testid="upcoming">
          <div class="panel-header"><h2 class="panel-title">{{ __('Upcoming') }}</h2></div>
          <div class="panel-body !py-1">
            <p v-if="!data.upcoming.length" class="py-4 text-sm text-ink-muted">{{ __('No upcoming bookings') }}</p>
            <BookingMiniList v-else :rows="data.upcoming.slice(0, 5)" show-date />
          </div>
          <div class="panel-footer">
            <RouterLink to="/bookings" class="btn btn-link btn-sm">{{ __('View all bookings') }}</RouterLink>
          </div>
        </section>
      </div>
    </div>
  </div>

  <UiDialog :open="!!declining" :title="__('Decline this request?')" size="sm" icon="lucide-circle-x" tone="danger" @update:open="(v) => !v && (declining = null)">
    <p class="text-sm text-ink-muted">
      {{ __('{0} will be told the request was declined.', [declining?.invitee_name || '']) }}
    </p>
    <label class="mt-3 block text-sm font-semibold text-ink" for="decline-reason">{{ __('Reason') }} <span class="font-normal text-ink-faint">({{ __('Optional') }})</span></label>
    <textarea id="decline-reason" v-model="reason" class="form-input mt-1 w-full" rows="3" maxlength="500" data-testid="decline-reason"></textarea>
    <template #actions>
      <button type="button" class="btn btn-outline" @click="declining = null">{{ __('Keep request') }}</button>
      <button type="button" class="btn btn-danger" :disabled="busy === declining?.uid" data-testid="decline-confirm" @click="confirmDecline">{{ __('Decline') }}</button>
    </template>
  </UiDialog>
</template>
