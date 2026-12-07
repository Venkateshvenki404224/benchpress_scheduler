<script setup lang="ts">
// Booking detail drawer: the child route /bookings/:uid. A right-hand sheet on reka-ui's Dialog parts (full width on a
// phone) with when, who, answers, history and integration status per provider, plus the actions the status allows:
// Pending: Accept, Decline. Confirmed (future): Reschedule, Cancel. Cancel and Decline ask for confirmation and an
// optional message. Emits `changed` after any write so the list reloads. A 403 or 404 shows "Not allowed" / "not found".
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DialogClose, DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import { UiBadge, UiButton, UiDialog, UiSwitch, toast } from '@/components/ui'
import StateMessage from '@/components/common/StateMessage.vue'
import ReschedulePicker from '@/components/host/ReschedulePicker.vue'
import { api, ApiError } from '@/api'
import { __ } from '@/i18n'
import { errorCode, errorMessage } from '@/lib/errors'
import { dateTime, hostZone, statusTone, timeRange, dayLong, zoneAbbr } from '@/lib/when'

const emit = defineEmits<{ changed: [] }>()
const route = useRoute()
const router = useRouter()
const uid = computed(() => String(route.params.uid || ''))

const loading = ref(true)
const error = ref<any>(null)
const data = ref<any>(null)
const busy = ref(false)
const actionError = ref('')
const dialog = ref<'' | 'cancel' | 'decline' | 'reschedule'>('')
const message = ref('')

const b = computed(() => data.value?.booking || null)
const forbidden = computed(() => error.value?.status === 403)
const missing = computed(() => error.value?.status === 404)
const isFuture = computed(() => !!b.value && new Date(b.value.end).getTime() > Date.now())
// A past Confirmed booking can be marked as a no-show (and the mark undone) by anyone who can open it.
const canMarkNoShow = computed(() => !!b.value && ['Confirmed', 'Completed'].includes(b.value.status) && !isFuture.value)
const canRespond = computed(() => b.value?.status === 'Pending')
const canChange = computed(() => !!b.value && ['Confirmed', 'Pending'].includes(b.value.status) && isFuture.value)
const canReschedule = computed(() => canChange.value && b.value?.kind !== 'Group')
// Each answer under the question's label exactly as the host wrote it (answer_rows); an answer to a removed
// question shows its key as a sentence ("company_size" -> "Company size").
const keyText = (k: string) => {
  const t = k.replace(/_/g, ' ').trim()
  return t.charAt(0).toUpperCase() + t.slice(1)
}
const valueText = (v: unknown) => (Array.isArray(v) ? v.join(', ') : String(v ?? ''))
const answers = computed(() => {
  const rows = b.value?.answer_rows
  if (Array.isArray(rows)) return rows.map((r: any) => [r.label || keyText(String(r.key || '')), valueText(r.value)] as [string, string])
  const a = b.value?.answers
  if (!a || typeof a !== 'object') return [] as [string, string][]
  return Object.entries(a).map(([k, v]) => [keyText(k), valueText(v)] as [string, string])
})

// History rows in words. The no-show ones match the toasts of the Attendance switch.
const HISTORY: Record<string, string> = {
  created: __('Created'),
  accepted: __('Accepted'),
  declined: __('Declined'),
  expired: __('Expired'),
  rescheduled: __('Rescheduled'),
  cancelled: __('Cancelled'),
  no_show_marked: __('Marked as a no-show'),
  no_show_cleared: __('No-show mark removed'),
}
const historyText = (action: string) => HISTORY[action] || keyText(action || '')

// Integration rows: one clean name per job ("Email", "Google Calendar", "Zoho CRM", "Webhook") and the status word
// as the Activity log prints it.
function integrationName(i: { kind?: string; provider?: string }): string {
  const p = String(i.provider || '').trim()
  switch (i.kind) {
    case 'mail':
      return __('Email')
    case 'calendar':
      return p ? __('{0} Calendar', [p]) : __('Calendar')
    case 'meeting':
      return p === 'Google' ? __('Google Meet') : p === 'Zoho' ? __('Zoho Meeting') : p ? __('{0} meeting', [p]) : __('Video meeting')
    case 'crm':
      return p ? __('{0} CRM', [p]) : __('CRM')
    case 'webhook':
      return __('Webhook')
    default:
      return keyText(String(i.kind || p || ''))
  }
}
const statusText = (s: string) => __(s)

async function load() {
  loading.value = true
  error.value = null
  try {
    data.value = await api.get('host.get_booking', { uid: uid.value })
  } catch (e) {
    error.value = e
    data.value = null
  } finally {
    loading.value = false
  }
}
watch(uid, () => uid.value && load(), { immediate: true })

function close() {
  router.push('/bookings')
}
function openDialog(d: 'cancel' | 'decline' | 'reschedule') {
  message.value = ''
  actionError.value = ''
  dialog.value = d
}

async function run(method: string, args: Record<string, any>, done: string) {
  busy.value = true
  actionError.value = ''
  try {
    await api.post(method, { uid: uid.value, ...args })
    toast.success(done)
    dialog.value = ''
    emit('changed')
    await load()
  } catch (e: any) {
    if (errorCode(e) === 'SLOT_TAKEN') actionError.value = __('That time was just taken. Pick another.')
    else actionError.value = errorMessage(e)
    if (!dialog.value) toast.error(actionError.value)
  } finally {
    busy.value = false
  }
}
const accept = () => run('host.accept_booking', {}, __('Booking accepted'))
const decline = () => run('host.decline_booking', { reason: message.value.trim() }, __('Booking declined'))
const cancel = () => run('host.cancel_booking', { reason: message.value.trim() }, __('Booking cancelled'))
async function setNoShow(on: boolean) {
  if (busy.value) return
  busy.value = true
  try {
    await api.post('reports.set_no_show', { uid: uid.value, no_show: on })
    toast.success(on ? __('Marked as a no-show') : __('No-show mark removed'))
    emit('changed')
    await load()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = false
  }
}
const reschedule = (start: string) => run('host.reschedule_booking', { start }, __('Booking rescheduled'))
void ApiError
</script>

<template>
  <DialogRoot :open="true" @update:open="(v) => !v && close()">
    <DialogPortal>
      <DialogOverlay class="fixed inset-0 z-bc-dialog bg-backdrop/50" />
      <DialogContent
        :aria-describedby="undefined"
        class="fixed inset-y-0 right-0 z-bc-dialog flex w-full flex-col overflow-hidden bg-surface shadow-xl sm:max-w-md"
        data-testid="booking-drawer"
        @interact-outside="(e: Event) => dialog && e.preventDefault()"
        @escape-key-down="(e: Event) => dialog && e.preventDefault()"
      >
        <div class="flex items-center justify-between gap-3 border-b border-line px-5 py-4">
          <DialogTitle class="modal-title truncate text-ink">{{ b ? b.event_title : __('Booking') }}</DialogTitle>
          <DialogClose class="header-btn size-8 bg-transparent" :aria-label="__('Close')" data-testid="drawer-close">
            <span class="lucide-x size-5" aria-hidden="true"></span>
          </DialogClose>
        </div>

        <div class="flex-1 overflow-y-auto px-5 py-4">
          <StateMessage v-if="loading && !data" state="loading" :rows="5" />
          <div v-else-if="forbidden" class="py-6" role="alert" data-testid="drawer-forbidden">
            <p class="flex items-center gap-2 font-semibold text-ink"><span class="lucide-lock size-4" aria-hidden="true"></span>{{ __('Not allowed') }}</p>
            <p class="mt-1 text-sm text-ink-muted">{{ __('This booking belongs to someone else, so you cannot open it.') }}</p>
          </div>
          <div v-else-if="missing" class="py-6" role="alert" data-testid="drawer-missing">
            <p class="font-semibold text-ink">{{ __('Booking not found') }}</p>
            <p class="mt-1 text-sm text-ink-muted">{{ __('It may have been removed.') }}</p>
          </div>
          <StateMessage v-else-if="error" state="error" :error="error" @retry="load" />

          <div v-else-if="b" class="space-y-6" data-testid="drawer-body">
            <section>
              <UiBadge :tone="statusTone(b.status)" data-testid="drawer-status">{{ __(b.status) }}</UiBadge>
              <UiBadge v-if="b.no_show" tone="attention" icon="lucide-user-x" class="ml-1" data-testid="drawer-no-show-badge">{{ __('No-show') }}</UiBadge>
              <p class="mt-3 text-sm font-semibold text-ink">{{ dayLong(b.start) }}</p>
              <p class="text-sm tabular-nums text-ink-muted" data-testid="drawer-time">
                {{ timeRange(b.start, b.end) }} {{ zoneAbbr(b.start) }}
              </p>
              <p class="text-xs text-ink-faint">{{ hostZone() }}</p>
            </section>

            <section>
              <h3 class="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Invitee') }}</h3>
              <p class="text-sm font-semibold text-ink">{{ b.invitee_name }}</p>
              <p class="text-sm text-ink-muted">{{ b.invitee_email }}</p>
              <h3 class="mb-1 mt-4 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Host') }}</h3>
              <p class="text-sm text-ink">{{ (b.hosts || []).join(', ') }}</p>
              <h3 class="mb-1 mt-4 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Where') }}</h3>
              <p class="text-sm text-ink">{{ b.location?.text || b.location?.type || b.location_type }}</p>
              <p v-if="b.join_url" class="mt-1 break-all text-sm">
                <a :href="b.join_url" target="_blank" rel="noopener noreferrer" class="font-semibold text-primary hover:underline">{{ __('Open video link') }}</a>
              </p>
            </section>

            <section v-if="canMarkNoShow || b.no_show" data-testid="drawer-no-show">
              <h3 class="mb-1 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Attendance') }}</h3>
              <UiSwitch
                :model-value="!!b.no_show"
                :disabled="busy || !canMarkNoShow"
                :label="__('Invitee did not show up')"
                :help="b.no_show && b.no_show_at ? __('Marked on {0}', [dateTime(b.no_show_at)]) : __('Counts in your no-show rate on the Reports page.')"
                data-testid="no-show-switch"
                @update:model-value="setNoShow"
              />
            </section>

            <section v-if="answers.length" data-testid="drawer-answers">
              <h3 class="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Answers') }}</h3>
              <dl class="space-y-2 text-sm">
                <div v-for="[k, v] in answers" :key="k">
                  <dt class="text-xs text-ink-muted" data-testid="answer-label">{{ k }}</dt>
                  <dd class="whitespace-pre-wrap break-words text-ink">{{ v }}</dd>
                </div>
              </dl>
            </section>

            <section data-testid="drawer-integrations">
              <h3 class="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('Integrations') }}</h3>
              <p v-if="!(data.integrations || []).length" class="text-sm text-ink-muted">{{ __('Nothing was sent to other services for this booking.') }}</p>
              <ul v-else class="divide-y divide-line">
                <li v-for="(i, n) in data.integrations" :key="n" class="py-2 text-sm">
                  <div class="flex items-center justify-between gap-2">
                    <span class="font-semibold text-ink" data-testid="integration-name">{{ integrationName(i) }}</span>
                    <UiBadge :tone="/fail|dead|error/i.test(i.status) ? 'danger' : /sent|done|ok|success/i.test(i.status) ? 'success' : 'neutral'" data-testid="integration-status">{{ statusText(i.status) }}</UiBadge>
                  </div>
                  <p v-if="i.reason" class="mt-0.5 text-xs text-ink-muted">{{ i.reason }}</p>
                </li>
              </ul>
            </section>

            <section data-testid="drawer-history">
              <h3 class="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-faint">{{ __('History') }}</h3>
              <ol class="space-y-2 border-l border-line pl-4">
                <li v-for="(h, n) in data.history || []" :key="n" class="text-sm">
                  <span class="font-semibold text-ink" data-testid="history-action">{{ historyText(String(h.action || '')) }}</span>
                  <span v-if="h.by" class="text-ink-muted"> · {{ h.by }}</span>
                  <div class="text-xs text-ink-faint">{{ dateTime(h.at) }}</div>
                </li>
              </ol>
            </section>
          </div>
        </div>

        <div v-if="b && (canRespond || canChange)" class="flex flex-wrap items-center gap-2 border-t border-line px-5 py-3" data-testid="drawer-actions">
          <template v-if="canRespond">
            <UiButton variant="primary" :loading="busy" data-testid="accept" @click="accept">{{ __('Accept') }}</UiButton>
            <UiButton variant="outline-danger" :disabled="busy" data-testid="decline" @click="openDialog('decline')">{{ __('Decline') }}</UiButton>
          </template>
          <UiButton v-if="canReschedule" variant="outline" :disabled="busy" data-testid="reschedule" @click="openDialog('reschedule')">{{ __('Reschedule') }}</UiButton>
          <UiButton v-if="canChange && !canRespond" variant="outline-danger" :disabled="busy" data-testid="cancel" @click="openDialog('cancel')">{{ __('Cancel booking') }}</UiButton>
          <UiButton v-else-if="canChange" variant="ghost" :disabled="busy" data-testid="cancel" @click="openDialog('cancel')">{{ __('Cancel booking') }}</UiButton>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>

  <UiDialog
    :open="dialog === 'cancel' || dialog === 'decline'"
    :title="dialog === 'decline' ? __('Decline this booking?') : __('Cancel this booking?')"
    size="sm"
    role="alertdialog"
    icon="lucide-triangle-alert"
    tone="danger"
    :data-testid="'confirm-' + dialog"
    @update:open="(v) => !v && (dialog = '')"
  >
    <p class="text-sm text-ink-muted">
      {{ dialog === 'decline' ? __('The invitee is told the request was declined.') : __('The invitee is told the booking was cancelled and the time is freed.') }}
    </p>
    <label for="bk-msg" class="form-label mt-3">{{ __('Message to the invitee (optional)') }}</label>
    <textarea id="bk-msg" v-model="message" rows="3" maxlength="500" class="form-input" data-testid="confirm-message"></textarea>
    <p v-if="actionError" role="alert" class="mt-2 text-sm font-semibold text-bc-danger-ink">{{ actionError }}</p>
    <template #actions>
      <UiButton variant="outline" :disabled="busy" @click="dialog = ''">{{ __('Keep booking') }}</UiButton>
      <UiButton variant="danger" :loading="busy" data-testid="confirm-yes" @click="dialog === 'decline' ? decline() : cancel()">
        {{ dialog === 'decline' ? __('Decline') : __('Cancel booking') }}
      </UiButton>
    </template>
  </UiDialog>

  <ReschedulePicker
    :open="dialog === 'reschedule'"
    :uid="uid"
    :current-start="b?.start"
    :busy="busy"
    :error="dialog === 'reschedule' ? actionError : ''"
    @update:open="(v) => !v && (dialog = '')"
    @pick="reschedule"
  />
</template>
