<script setup lang="ts">
// Bookings (plan 4.1, T-30): tabs Upcoming / Pending / Past / Cancelled, filters (event type, host for admins and
// team managers, dates), search by invitee name or email, a paged table, and the detail drawer as the child route
// /bookings/:uid. A 403 shows "Not allowed", not a blank screen.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import BookingTable, { type BookingRow } from '@/components/host/BookingTable.vue'
import DateFilter from '@/components/host/DateFilter.vue'
import { UiDialog, UiButton, UiInput, UiSelect, UiTabs, toast } from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { isAdmin } from '@/stores/session'

const PAGE = 20
const route = useRoute()
const tab = ref('upcoming')
const eventType = ref('')
const host = ref('')
const dateFrom = ref('')
const dateTo = ref('')
const search = ref('')
const page = ref(1)

const rows = ref<BookingRow[]>([])
const total = ref(0)
const loading = ref(true)
const error = ref<any>(null)
const eventTypes = ref<{ label: string; value: string }[]>([])
const hosts = ref<{ label: string; value: string }[]>([])
const canFilterHost = ref(isAdmin())

const tabs = computed(() => [
  { value: 'upcoming', label: __('Upcoming') },
  { value: 'pending', label: __('Pending') },
  { value: 'past', label: __('Past') },
  { value: 'cancelled', label: __('Cancelled') },
])
const forbidden = computed(() => error.value?.status === 403)
const filtered = computed(() => !!(eventType.value || host.value || dateFrom.value || dateTo.value || search.value))
const pages = computed(() => Math.max(1, Math.ceil(total.value / PAGE)))
const emptyText = computed(() =>
  filtered.value
    ? __('No bookings match these filters.')
    : { upcoming: __('No upcoming bookings.'), pending: __('No requests are waiting for you.'), past: __('No past bookings.'), cancelled: __('No cancelled bookings.') }[tab.value],
)

let seq = 0
async function load() {
  const mine = ++seq
  loading.value = true
  error.value = null
  try {
    const r = await api.get<{ rows: BookingRow[]; total: number }>('host.list_bookings', {
      tab: tab.value,
      event_type: eventType.value,
      host: host.value,
      date_from: dateFrom.value,
      date_to: dateTo.value,
      search: search.value.trim(),
      page: page.value,
      page_size: PAGE,
    })
    if (mine !== seq) return
    rows.value = Array.isArray(r?.rows) ? r.rows : []
    total.value = Number(r?.total || 0)
  } catch (e) {
    if (mine !== seq) return
    error.value = e
    rows.value = []
    total.value = 0
  } finally {
    if (mine === seq) loading.value = false
  }
}

let timer: ReturnType<typeof setTimeout> | undefined
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    page.value = 1
    load()
  }, 300)
})
watch([tab, eventType, host, dateFrom, dateTo], () => {
  page.value = 1
  load()
})
onBeforeUnmount(() => clearTimeout(timer))

function go(d: number) {
  page.value += d
  load()
}
function clearFilters() {
  eventType.value = host.value = dateFrom.value = dateTo.value = search.value = ''
}

onMounted(async () => {
  load()
  const scopes = isAdmin() ? ['all'] : ['mine', 'team']
  Promise.all(scopes.map((scope) => api.get<any[]>('host.list_event_types', { scope }).catch(() => [] as any[])))
    .then((lists) => {
      const seen = new Set<string>()
      const out: { label: string; value: string }[] = []
      for (const e of lists.flat()) {
        if (e && !seen.has(e.name)) {
          seen.add(e.name)
          out.push({ label: e.title, value: e.name })
        }
      }
      eventTypes.value = out
    })
  try {
    const teams = isAdmin() ? [] : await api.get<any[]>('host.list_teams')
    if (isAdmin() || (teams || []).some((t) => t.can_manage)) {
      canFilterHost.value = true
      const h = await api.get<any[]>('host.list_hosts_for_picker')
      hosts.value = (h || []).map((x) => ({ label: x.display_name, value: x.name }))
    }
  } catch {
    // the host filter just stays hidden
  }
})

// Quick actions on Pending rows
const declining = ref<BookingRow | null>(null)
const reason = ref('')
const busy = ref('')
const actionError = ref('')
async function accept(r: BookingRow) {
  busy.value = r.uid
  try {
    await api.post('host.accept_booking', { uid: r.uid })
    toast.success(__('Booking accepted'))
    await load()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = ''
  }
}
function askDecline(r: BookingRow) {
  declining.value = r
  reason.value = ''
  actionError.value = ''
}
async function decline() {
  if (!declining.value) return
  busy.value = declining.value.uid
  actionError.value = ''
  try {
    await api.post('host.decline_booking', { uid: declining.value.uid, reason: reason.value.trim() })
    toast.success(__('Booking declined'))
    declining.value = null
    await load()
  } catch (e) {
    actionError.value = errorMessage(e)
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <PageHeader :title="__('Bookings')" />

  <div v-if="forbidden" class="panel p-6" role="alert" data-testid="bookings-forbidden">
    <p class="flex items-center gap-2 font-semibold text-ink"><span class="lucide-lock size-4" aria-hidden="true"></span>{{ __('Not allowed') }}</p>
    <p class="mt-1 text-sm text-ink-muted">{{ __('Your role cannot see bookings. Ask a workspace admin for access.') }}</p>
  </div>

  <template v-else>
    <UiTabs v-model="tab" :tabs="tabs" :ariaLabel="__('Booking status')" />

    <div class="mt-4 flex flex-wrap items-end gap-3" data-testid="booking-filters">
      <div class="w-full sm:w-64">
        <UiInput v-model="search" :label="__('Search')" icon="lucide-search" :placeholder="__('Invitee name or email')" data-testid="booking-search" />
      </div>
      <div v-if="eventTypes.length" class="w-full sm:w-52">
        <UiSelect v-model="eventType" :label="__('Event type')" :options="[{ label: __('All event types'), value: '' }, ...eventTypes]" data-testid="filter-event-type" />
      </div>
      <div v-if="canFilterHost && hosts.length" class="w-full sm:w-52">
        <UiSelect v-model="host" :label="__('Host')" :options="[{ label: __('All hosts'), value: '' }, ...hosts]" data-testid="filter-host" />
      </div>
      <DateFilter v-model="dateFrom" :label="__('From')" />
      <DateFilter v-model="dateTo" :label="__('To')" />
      <button v-if="filtered" type="button" class="btn btn-ghost btn-sm mb-1" data-testid="clear-filters" @click="clearFilters">{{ __('Clear filters') }}</button>
    </div>

    <div class="panel mt-4 p-4" :aria-busy="loading">
      <StateMessage v-if="error" state="error" :error="error" @retry="load" />
      <StateMessage v-else-if="loading && !rows.length" state="loading" :rows="5" />
      <StateMessage v-else-if="!rows.length" state="empty" :message="emptyText" data-testid="bookings-empty" />
      <template v-else>
        <BookingTable :rows="rows" :active-uid="String(route.params.uid || '')" :show-host="canFilterHost" @accept="accept" @decline="askDecline" />
        <div class="mt-3 flex items-center justify-between gap-2 text-sm text-ink-muted">
          <span data-testid="bookings-total">{{ plural(total, '{0} booking', '{0} bookings') }}</span>
          <span v-if="pages > 1" class="flex items-center gap-2">
            <button type="button" class="btn btn-outline btn-sm" :disabled="page <= 1" data-testid="page-prev" @click="go(-1)">{{ __('Previous') }}</button>
            <span class="tabular-nums">{{ page }} / {{ pages }}</span>
            <button type="button" class="btn btn-outline btn-sm" :disabled="page >= pages" data-testid="page-next" @click="go(1)">{{ __('Next') }}</button>
          </span>
        </div>
      </template>
    </div>

    <RouterView v-slot="{ Component }">
      <component :is="Component" @changed="load" />
    </RouterView>

    <UiDialog :open="!!declining" :title="__('Decline this booking?')" size="sm" role="alertdialog" icon="lucide-triangle-alert" tone="danger" data-testid="decline-dialog" @update:open="(v) => !v && (declining = null)">
      <p class="text-sm text-ink-muted">{{ __('The invitee is told the request was declined.') }}</p>
      <label for="row-decline-msg" class="form-label mt-3">{{ __('Message to the invitee (optional)') }}</label>
      <textarea id="row-decline-msg" v-model="reason" rows="3" maxlength="500" class="form-input"></textarea>
      <p v-if="actionError" role="alert" class="mt-2 text-sm font-semibold text-bc-danger-ink">{{ actionError }}</p>
      <template #actions>
        <UiButton variant="outline" @click="declining = null">{{ __('Keep request') }}</UiButton>
        <UiButton variant="danger" :loading="!!busy" data-testid="decline-yes" @click="decline">{{ __('Decline') }}</UiButton>
      </template>
    </UiDialog>
  </template>
</template>
