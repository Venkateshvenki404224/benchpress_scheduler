<script setup lang="ts">
// Event types list (plan 4.1, design notes 4.3): cards with colour, duration, kind, link, an on/off switch and a menu
// (Edit, Duplicate, Preview, Delete). "New event type" is a menu: Blank or a template. Nothing is created until the
// editor's Create button.
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiDialog, UiEmptyState, UiMenu, UiTabs, type UiMenuGroup } from '@/components/ui'
import EventTypeCard, { type EventTypeRowData } from '@/components/host/eventtype/EventTypeCard.vue'
import { absoluteUrl, copyText } from '@/components/host/eventtype/clipboard'
import { previewPath } from '@/components/host/eventtype/model'
import { eventTemplates } from '@/lib/templates'
import { __, plural } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { session } from '@/stores/session'

const router = useRouter()
const rows = ref<EventTypeRowData[]>([])
const loading = ref(true)
const error = ref<unknown>(null)
const hasTeams = ref(false)
const scope = ref<'mine' | 'team' | 'all'>(session.isAdmin ? 'all' : 'mine')
const busy = ref<string | null>(null)

let seq = 0
async function load() {
  const my = ++seq
  loading.value = true
  error.value = null
  try {
    const data = await api.get<EventTypeRowData[]>('host.list_event_types', { scope: scope.value })
    if (my === seq) rows.value = Array.isArray(data) ? data : []
  } catch (e) {
    if (my === seq) error.value = e
  } finally {
    if (my === seq) loading.value = false
  }
}
onMounted(async () => {
  load()
  try {
    const teams = await api.get<unknown[]>('host.list_teams')
    hasTeams.value = Array.isArray(teams) && teams.length > 0
  } catch {
    hasTeams.value = false
  }
})
watch(scope, load)

const scopeTabs = computed(() => [
  { value: 'mine', label: __('Mine') },
  { value: 'team', label: __('Team') },
  ...(session.isAdmin ? [{ value: 'all', label: __('All') }] : []),
])
const showScope = computed(() => session.isAdmin || hasTeams.value)

const newMenu = computed<UiMenuGroup[]>(() => [
  { items: [{ label: __('Blank'), icon: 'lucide-file-plus', testid: 'new-blank', onSelect: () => router.push('/event-types/new') }] },
  {
    label: __('Start from a template'),
    items: eventTemplates().map((t) => ({
      label: t.label,
      icon: 'lucide-sparkles',
      testid: 'new-template-' + t.id,
      onSelect: () => router.push({ path: '/event-types/new', query: { template: t.id } }),
    })),
  },
])

async function copyLink(r: EventTypeRowData) {
  if (await copyText(absoluteUrl(r.url))) toast.success(__('Link copied'))
  else toast.error(__('Could not copy. Select the link and copy it yourself.'))
}
// Turning off a type with bookings still to come asks first and says those bookings stay (R-08).
const turningOff = ref<EventTypeRowData | null>(null)
const upcomingLine = (n: number) =>
  plural(n, 'Its {0} upcoming booking stays: the invitee can still reschedule or cancel it.', 'Its {0} upcoming bookings stay: invitees can still reschedule or cancel them.')
function onToggle(r: EventTypeRowData, on: boolean) {
  if (!on && (r.upcoming || 0) > 0) turningOff.value = r
  else toggle(r, on)
}
async function toggle(r: EventTypeRowData, on: boolean) {
  turningOff.value = null
  const before = r.is_active
  r.is_active = on ? 1 : 0
  busy.value = r.name
  try {
    const res = await api.post<{ upcoming?: number }>('host.set_event_type_active', { name: r.name, active: on })
    if (typeof res?.upcoming === 'number') r.upcoming = res.upcoming
    const kept = !on && res?.upcoming ? ' ' + upcomingLine(res.upcoming) : ''
    toast.success(on ? __('{0} is on.', [r.title]) : __('{0} is off. Its link shows "Page not found".', [r.title]) + kept)
  } catch (e) {
    r.is_active = before
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
async function duplicate(r: EventTypeRowData) {
  busy.value = r.name
  try {
    const copy = await api.post<{ name: string; title: string }>('host.duplicate_event_type', { name: r.name })
    toast.success(__('{0} created', [copy?.title || r.title]))
    await load()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
const preview = (r: EventTypeRowData) => window.open(previewPath(r.url), '_blank', 'noopener')

const deleting = ref<EventTypeRowData | null>(null)
const deleteError = ref('')
const deleteBusy = ref(false)
async function confirmDelete() {
  const r = deleting.value
  if (!r) return
  deleteBusy.value = true
  deleteError.value = ''
  try {
    await api.post('host.delete_event_type', { name: r.name })
    toast.success(__('{0} deleted', [r.title]))
    deleting.value = null
    await load()
  } catch (e) {
    deleteError.value = errorMessage(e)
  } finally {
    deleteBusy.value = false
  }
}
</script>

<template>
  <PageHeader :title="__('Event types')" :subtitle="__('Meetings people can book with you.')">
    <template #actions>
      <UiMenu :groups="newMenu" align="end" content-class="w-64" :aria-label="__('New event type')">
        <template #trigger>
          <button type="button" class="btn btn-primary max-lg:min-h-11" data-testid="new-event-type">
            <span class="lucide-plus size-4" aria-hidden="true"></span>{{ __('New event type') }}<span class="lucide-chevron-down size-4" aria-hidden="true"></span>
          </button>
        </template>
      </UiMenu>
    </template>
  </PageHeader>

  <div v-if="showScope" class="mb-4"><UiTabs v-model="scope" :tabs="scopeTabs" variant="segmented" :ariaLabel="__('Which event types')" /></div>

  <StateMessage v-if="loading && !rows.length" state="loading" :rows="4" data-testid="et-loading" />
  <StateMessage v-else-if="error && !rows.length" state="error" :error="error" data-testid="et-error" @retry="load" />
  <UiEmptyState v-else-if="!rows.length" icon="lucide-calendar-plus" :title="__('Create your first event type')" data-testid="et-empty">
    {{ __('An event type is a kind of meeting people can book, like a 30 minute intro call.') }}
    <template #actions>
      <RouterLink to="/event-types/new" class="btn btn-primary">{{ __('Create event type') }}</RouterLink>
      <RouterLink :to="{ path: '/event-types/new', query: { template: 'sales-demo' } }" class="btn btn-outline">{{ __('Start from a template') }}</RouterLink>
    </template>
  </UiEmptyState>
  <div v-else class="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" data-testid="et-grid" :aria-busy="loading">
    <EventTypeCard
      v-for="r in rows"
      :key="r.name"
      :row="r"
      :show-owner="scope !== 'mine'"
      :busy="busy === r.name"
      @copy="copyLink(r)"
      @toggle="(v) => onToggle(r, v)"
      @edit="router.push('/event-types/' + encodeURIComponent(r.name))"
      @duplicate="duplicate(r)"
      @preview="preview(r)"
      @remove="((deleteError = ''), (deleting = r))"
    />
  </div>

  <UiDialog
    :open="!!turningOff"
    :title="__('Turn \'{0}\' off?', [turningOff?.title || ''])"
    size="sm"
    icon="lucide-power"
    tone="warning"
    data-testid="turn-off-dialog"
    @update:open="(v) => !v && (turningOff = null)"
  >
    <p class="text-sm text-ink-muted">{{ __('Nobody can book it any more and its link shows "Page not found".') }}</p>
    <p class="mt-2 text-sm font-semibold text-ink" data-testid="turn-off-upcoming">{{ upcomingLine(turningOff?.upcoming || 0) }}</p>
    <template #actions>
      <button type="button" class="btn btn-outline" @click="turningOff = null">{{ __('Keep it on') }}</button>
      <button type="button" class="btn btn-primary" data-testid="turn-off-confirm" @click="turningOff && toggle(turningOff, false)">{{ __('Turn off') }}</button>
    </template>
  </UiDialog>

  <UiDialog :open="!!deleting" :title="__('Delete \'{0}\'?', [deleting?.title || ''])" size="sm" icon="lucide-trash-2" tone="danger" @update:open="(v) => !v && (deleting = null)">
    <p class="text-sm text-ink-muted">{{ __('People with this link will see "Page not found". Past bookings stay.') }}</p>
    <p v-if="deleteError" class="mt-3 text-sm font-semibold text-danger" role="alert" data-testid="delete-error">{{ deleteError }}</p>
    <template #actions>
      <button type="button" class="btn btn-outline" @click="deleting = null">{{ __('Cancel') }}</button>
      <button type="button" class="btn btn-danger" :disabled="deleteBusy" data-testid="delete-confirm" @click="confirmDelete">{{ __('Delete') }}</button>
    </template>
  </UiDialog>
</template>
