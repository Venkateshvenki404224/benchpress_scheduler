<script setup lang="ts">
// Assignment rules (A-05; admin only; Settings dialog, Workspace group, section key `assignment-rules`;
// docs/assignment-rules/44-ux.md §1 and §4). Every rule in the order the engine checks them (priority high to low,
// then title A to Z, as admin.list_assignment_rules answers), with its condition, days, event types, method, hosts,
// priority and an on/off switch; New and Edit open RuleDialog; Delete asks through UiAlertDialog.
// A host never sees this screen: the router sends them to /forbidden (lib/settings.ts admin section), and every
// admin.*assignment_rule* method answers 403 to anyone who is not a workspace admin (the forbidden state below covers
// a role taken away while the screen is open).
// States through UiDataState: loading (nothing for a second, then three row outlines), empty (with or without round
// robin event types), error with Try again, forbidden, offline (never loaded), ready; plus the orphan note (rules but
// no round robin event type left) and the offline note (list shown, every change disabled).
// The switch acts at once (no question: no booking is lost); a refusal puts the switch back and says why in the row.
// After Create or Save the dialog closes, the list reloads and focus goes to the row's title; after Delete to the
// next row's title, or "New rule".
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import { UiAlertDialog, UiBadge, UiButton, UiDataState, UiSwitch, UiTable, failureState, type UiColumn, type UiDataStatus } from '@/components/ui'
import RuleDialog from '@/components/host/assignment/RuleDialog.vue'
import type { RuleOptions, RuleRow } from '@/components/host/assignment/model'
import { conditionText, daysText, eventTypesText, hostsText, methodLabel } from '@/components/host/assignment/summary'
import { api } from '@/api'
import { __ } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { connection } from '@/stores/ui'

const rules = ref<RuleRow[]>([])
const options = ref<RuleOptions | null>(null)
const loaded = ref(false)
const loading = ref(true)
const error = ref<unknown>(null)

// Loading shows nothing for the first second, then the outline (UI 44 §6.0).
const slow = ref(false)
let slowTimer: number | undefined
function startSlowTimer() {
  window.clearTimeout(slowTimer)
  slow.value = false
  slowTimer = window.setTimeout(() => (slow.value = true), 1000)
}
onBeforeUnmount(() => window.clearTimeout(slowTimer))

async function loadOptions() {
  try {
    const r = await api.get<RuleOptions>('admin.get_assignment_rule_options', {})
    options.value = { ...r, event_types: Array.isArray(r?.event_types) ? r.event_types : [] }
  } catch {
    // The list still shows; the dialog loads the options again when it opens.
  }
}

let seq = 0
async function load() {
  const my = ++seq
  loading.value = true
  error.value = null
  if (!loaded.value) startSlowTimer()
  try {
    const [r] = await Promise.all([api.get<RuleRow[]>('admin.list_assignment_rules', {}), loadOptions()])
    if (my === seq) {
      rules.value = Array.isArray(r) ? r : []
      loaded.value = true
    }
  } catch (e) {
    if (my === seq) error.value = e
  } finally {
    if (my === seq) loading.value = false
  }
}
onMounted(load)
// "It loads when you are back online": a list that never loaded tries again when the link returns.
watch(
  () => connection.offline,
  (off) => {
    if (!off && !loaded.value && !loading.value) load()
  },
)

const state = computed<UiDataStatus>(() => {
  if (loaded.value) return rules.value.length ? 'ready' : 'empty'
  if (error.value) return failureState(error.value)
  return 'loading'
})
// Unknown (the options did not load) counts as "there are some": the dialog says more if not.
const hasRoundRobin = computed(() => !options.value || options.value.event_types.length > 0)
const orphaned = computed(() => !!options.value && options.value.event_types.length === 0 && rules.value.length > 0)
const offline = computed(() => connection.offline)
const showNew = computed(() => (state.value === 'ready' || state.value === 'empty') && hasRoundRobin.value)

const columns = computed<UiColumn[]>(() => [
  { key: 'rule', label: __('Rule'), primary: true },
  { key: 'event_types', label: __('Event types'), class: 'sm:max-lg:hidden' },
  { key: 'hosts', label: __('Hosts') },
  { key: 'priority', label: __('Priority'), num: true, align: 'right' },
  { key: 'enabled', label: __('On'), action: true },
  { key: 'actions', label: __('Actions'), align: 'right' },
])

const isOn = (r: RuleRow) => r.enabled === true || Number(r.enabled) === 1
const typeTitles = (r: RuleRow) => (r.event_types || []).map((e) => e.title)
const hostNames = (r: RuleRow) => (r.hosts || []).map((h) => h.display_name || h.host)
const isRoundRobin = (r: RuleRow) => r.rule !== 'Load Balancing'

function titleButton(name: string): HTMLElement | null {
  return document.querySelector<HTMLElement>(`[data-testid="rule-row-${CSS.escape(name)}"] [data-testid="rule-title"]`)
}

// -- New / Edit --
const dialogOpen = ref(false)
const editing = ref<RuleRow | null>(null)
let focusAfterSave = ''

function openNew() {
  editing.value = null
  dialogOpen.value = true
}
function openEdit(r: RuleRow) {
  editing.value = r
  dialogOpen.value = true
}
async function onSaved(row: RuleRow) {
  focusAfterSave = row?.name || ''
  dialogOpen.value = false
  await load()
  await nextTick()
  if (focusAfterSave) titleButton(focusAfterSave)?.focus()
}
function onDialogCloseFocus(e: Event) {
  // After a save the row's title takes focus once the list has reloaded (a new row did not exist before).
  if (!focusAfterSave) return
  e.preventDefault()
  titleButton(focusAfterSave)?.focus()
}
watch(dialogOpen, (o) => {
  if (o) focusAfterSave = ''
})

// -- On / off --
const busy = ref<Record<string, boolean>>({})
const rowError = ref<Record<string, string>>({})

function firstFieldMessage(e: unknown): string {
  const f = (e as { data?: { fields?: unknown } } | null)?.data?.fields
  if (f && typeof f === 'object' && !Array.isArray(f)) {
    const first = Object.values(f as Record<string, unknown>).find(Boolean)
    if (first) return Array.isArray(first) ? String(first[0]) : String(first)
  }
  return ''
}
async function setEnabled(r: RuleRow, on: boolean) {
  const before = r.enabled
  r.enabled = on ? 1 : 0
  busy.value = { ...busy.value, [r.name]: true }
  rowError.value = { ...rowError.value, [r.name]: '' }
  try {
    const row = await api.post<RuleRow>('admin.set_assignment_rule_enabled', { name: r.name, enabled: on })
    if (row && row.name === r.name) Object.assign(r, row)
  } catch (e) {
    r.enabled = before
    const status = Number((e as { status?: unknown } | null)?.status)
    const lost = connection.offline || (e as { name?: string } | null)?.name === 'TypeError' || [0, 502, 503, 504].includes(status)
    rowError.value = {
      ...rowError.value,
      [r.name]: lost ? __('Not changed. Check your connection, then try again.') : __('Not changed. {0}', [firstFieldMessage(e) || errorMessage(e)]),
    }
  } finally {
    busy.value = { ...busy.value, [r.name]: false }
  }
}

// -- Delete --
const deleting = ref<RuleRow | null>(null)
const deleteOpen = ref(false)
const deleteBusy = ref(false)
const deleteError = ref('')
let focusAfterDelete: string | null = null

function askDelete(r: RuleRow) {
  deleting.value = r
  deleteError.value = ''
  focusAfterDelete = null
  deleteOpen.value = true
}
async function confirmDelete() {
  const r = deleting.value
  if (!r) return
  deleteBusy.value = true
  deleteError.value = ''
  try {
    await api.post('admin.delete_assignment_rule', { name: r.name })
    const i = rules.value.findIndex((x) => x.name === r.name)
    rules.value = rules.value.filter((x) => x.name !== r.name)
    const next = rules.value[i] || rules.value[i - 1]
    focusAfterDelete = next ? next.name : ''
    deleteOpen.value = false
  } catch (e) {
    deleteError.value = __('Not deleted. {0}', [errorMessage(e)])
  } finally {
    deleteBusy.value = false
  }
}
function onDeleteCloseFocus(e: Event) {
  if (focusAfterDelete === null) return // kept: focus goes back to the Delete button
  e.preventDefault()
  const name = focusAfterDelete
  focusAfterDelete = null
  nextTick(() => {
    const el = name ? titleButton(name) : document.querySelector<HTMLElement>('[data-testid="rule-new"], [data-testid="rules-empty-new"]')
    el?.focus()
  })
}
</script>

<template>
  <div data-testid="page-assignment-rules">
    <PageHeader
      :title="__('Assignment rules')"
      :subtitle="
        __('You set this up for the whole workspace. Rules send round robin bookings to chosen hosts by the invitee\'s answer or the day of the meeting.')
      "
      subtitle-testid="rules-note"
    >
      <template v-if="showNew" #actions>
        <UiButton variant="primary" icon="lucide-plus" :label="__('New rule')" :disabled="offline" data-testid="rule-new" @click="openNew" />
      </template>
    </PageHeader>

    <UiDataState :state="state" :label="__('Assignment rules')" :error="error" data-testid="rules-state" @retry="load">
      <template #loading>
        <div data-testid="rules-loading">
          <span class="sr-only">{{ __('Loading {0}', [__('Assignment rules')]) }}</span>
          <div v-if="slow" class="flex flex-col divide-y divide-line" aria-hidden="true">
            <div v-for="i in 3" :key="i" class="flex flex-col gap-2 py-4">
              <div class="h-4 w-48 max-w-full rounded-control bg-sunk"></div>
              <div class="h-3 w-72 max-w-full rounded-control bg-sunk"></div>
            </div>
          </div>
        </div>
      </template>

      <template #empty>
        <div v-if="hasRoundRobin" class="max-w-[32rem] py-6" data-testid="rules-empty">
          <h2 class="text-md font-semibold text-ink">{{ __('No assignment rules yet') }}</h2>
          <p class="mt-1 text-sm text-ink-2">
            {{
              __(
                'A rule sends round robin bookings to the hosts you choose, by the invitee\'s answer or the day of the meeting. Without rules, each round robin event type takes turns among its own hosts.',
              )
            }}
          </p>
          <UiButton class="mt-4" variant="primary" icon="lucide-plus" :label="__('New rule')" :disabled="offline" data-testid="rules-empty-new" @click="openNew" />
        </div>
        <div v-else class="max-w-[32rem] py-6" data-testid="rules-no-rr">
          <h2 class="text-md font-semibold text-ink">{{ __('No round robin event types yet') }}</h2>
          <p class="mt-1 text-sm text-ink-2">{{ __('Rules work on round robin event types. Make a team, then make a round robin event type for it.') }}</p>
          <UiButton class="mt-4" to="/teams" :label="__('Open Teams')" data-testid="rules-no-rr-teams" />
        </div>
      </template>

      <template #error>
        <div role="alert" class="max-w-[30rem] py-2" data-testid="rules-error">
          <h2 class="text-md font-semibold text-ink">{{ __('Assignment rules did not load') }}</h2>
          <p class="mt-1 text-sm text-ink-2">{{ __('The server ran into a problem. Trying again may help.') }}</p>
          <UiButton class="mt-4" :label="__('Try again')" data-testid="rules-retry" @click="load" />
        </div>
      </template>

      <template #forbidden>
        <div class="max-w-[30rem] py-2" data-testid="rules-forbidden">
          <h2 class="text-md font-semibold text-ink">{{ __('You cannot see this') }}</h2>
          <p class="mt-1 text-sm text-ink-2">{{ __('Only Scheduler admins can see assignment rules. Ask a Scheduler admin in your workspace for access.') }}</p>
          <UiButton class="mt-4" to="/" :label="__('Go to Dashboard')" />
        </div>
      </template>

      <template #offline>
        <div class="max-w-[30rem] py-2" data-testid="rules-offline">
          <h2 class="text-md font-semibold text-ink">{{ __('You are offline') }}</h2>
          <p class="mt-1 text-sm text-ink-2">{{ __('This page needs a connection to load. It loads when you are back online.') }}</p>
          <UiButton class="mt-4" :label="__('Try again')" data-testid="rules-retry" @click="load" />
        </div>
      </template>

      <p v-if="offline" class="mb-4 text-sm text-ink-2" data-testid="rules-offline-note">
        {{ __('You are offline. Rules can be changed again when you are back online.') }}
      </p>
      <p v-if="orphaned" class="mb-4 text-sm text-ink-2" data-testid="rules-orphan-note">
        {{ __('None of these rules can be used now: no round robin event type is left. Make one, or delete the rules.') }}
      </p>

      <UiTable :columns="columns" :rows="rules" row-key="name" :hover="false" :caption="__('Assignment rules')" :row-testid="(r) => 'rule-row-' + r.name" data-testid="rules-list">
        <template #cell-rule="{ row: r }">
          <div class="flex min-w-0 max-w-[20rem] flex-col items-start gap-0.5">
            <!-- The quiet button's own padding is pulled back on the row (not on the button: a negative margin on the
                 button makes its row one margin too narrow and cuts the title). Long titles wrap. -->
            <div class="-ms-3 flex min-w-0 max-w-full flex-wrap items-center gap-x-2 gap-y-1">
              <UiButton
                variant="quiet"
                size="sm"
                class="h-auto max-w-full py-1 font-semibold"
                :disabled="offline"
                :aria-label="__('Edit {0}', [r.title])"
                data-testid="rule-title"
                @click="openEdit(r)"
                ><span class="whitespace-normal text-start [overflow-wrap:anywhere]">{{ r.title }}</span></UiButton
              >
              <UiBadge v-if="!isOn(r)" data-testid="rule-off">{{ __('Off') }}</UiBadge>
            </div>
            <p class="text-sm text-ink-2">
              <span data-testid="rule-condition">{{ conditionText(r) }}</span>, <span data-testid="rule-days">{{ daysText(r.days) }}</span>
            </p>
            <!-- 640 to 1023 px: the Event types column is hidden and its words join the Rule cell (44-ux §1.3). Below 640 px
                 the stacked row shows the column itself. -->
            <p class="hidden text-sm text-ink-2 sm:block lg:hidden">{{ __('Event types: {0}', [eventTypesText(typeTitles(r))]) }}</p>
            <p v-if="rowError[r.name]" role="alert" class="text-sm font-medium text-danger" data-testid="rule-row-error">{{ rowError[r.name] }}</p>
          </div>
        </template>

        <template #cell-event_types="{ row: r }">
          <span class="block max-w-[12rem] text-ink-2" :title="typeTitles(r).join(', ')" data-testid="rule-event-types">{{ eventTypesText(typeTitles(r)) }}</span>
        </template>

        <template #cell-hosts="{ row: r }">
          <div class="flex min-w-0 max-w-[16rem] flex-col gap-0.5 max-sm:items-end">
            <span class="font-medium text-ink" data-testid="rule-method">{{ methodLabel(r.rule) }}</span>
            <span class="text-ink-2" data-testid="rule-hosts">{{ hostsText(hostNames(r)) }}</span>
            <span v-if="isRoundRobin(r) && r.last_host_name" class="text-ink-2" data-testid="rule-last-host">{{
              __('Last assigned: {0}', [r.last_host_name])
            }}</span>
          </div>
        </template>

        <template #cell-priority="{ row: r }">
          <span class="tabular-nums text-ink" data-testid="rule-priority">{{ r.priority }}</span>
        </template>

        <template #cell-enabled="{ row: r }">
          <UiSwitch
            :model-value="isOn(r)"
            :disabled="!!busy[r.name] || offline"
            :aria-label="__('Use {0}', [r.title])"
            data-testid="rule-enabled"
            @update:model-value="(v: boolean) => setEnabled(r, v)"
          />
        </template>

        <template #cell-actions="{ row: r }">
          <UiButton
            variant="quiet"
            size="sm"
            icon="lucide-trash-2"
            class="text-ink-2"
            :disabled="offline"
            :aria-label="__('Delete {0}', [r.title])"
            data-testid="rule-delete"
            @click="askDelete(r)"
          />
        </template>
      </UiTable>

      <p class="mt-4 max-w-[48rem] text-sm text-ink-2" data-testid="rules-how">
        {{
          __(
            'When someone books a round robin event type, the rules are checked from the top. The first rule that fits the event type, the day of the meeting and the invitee\'s answer, and has a host free at that time, picks the host. If no rule fits, the event type picks from its own rotating hosts, by its own method: Round robin or Load balancing.',
          )
        }}
      </p>
    </UiDataState>

    <RuleDialog
      v-model:open="dialogOpen"
      :rule="editing"
      :options="options"
      @saved="onSaved"
      @options="(o: RuleOptions) => (options = o)"
      @close-auto-focus="onDialogCloseFocus"
    />

    <UiAlertDialog
      v-model:open="deleteOpen"
      :title="__('Delete {0}?', [deleting?.title || ''])"
      :description="__('New bookings no longer follow this rule. Bookings it already assigned keep their host.')"
      :confirm-label="__('Delete rule')"
      :cancel-label="__('Keep rule')"
      :loading="deleteBusy"
      confirm-testid="rule-delete-confirm"
      cancel-testid="rule-delete-keep"
      data-testid="rule-delete-dialog"
      @confirm="confirmDelete"
      @close-auto-focus="onDeleteCloseFocus"
    >
      <p v-if="deleteError" role="alert" class="text-sm font-medium text-danger" data-testid="rule-delete-error">{{ deleteError }}</p>
    </UiAlertDialog>
  </div>
</template>
