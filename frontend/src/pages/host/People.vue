<script setup lang="ts">
// People (S-10, T-29; admin only): every host profile, who has not signed in yet, invite a host, send the invite
// again, switch a host on or off. ux spec 44 sections 3.6, 6.8, 9 (row 6) and 10 (rows 36, 37).
// The server holds the rules: an invited user gets the Scheduler Host role only (admin.invite_host), and every
// admin.* method answers 403 to anyone who is not a workspace admin. A host never sees this screen: the router sends
// them to /forbidden (router meta.admin). The six states go through UiDataState: loading (nothing for a second, then
// four row outlines), empty, error with Try again, forbidden (403), offline (never loaded while offline), ready.
// Photos: host.list_hosts_for_picker (an existing call, no API change) gives each active host's photo, the same picture
// the header shows, so a person has one face on both (48-ceo-review M15); without one, or if that call fails, the
// avatar shows the initials.
// Invite state: admin.list_invite_states answers one row per host with the same `name` as admin.list_hosts
// (signed_in, invited_at, can_resend); the page joins them on `name`. If that call fails, the list still shows.
// Asking first: switching off a host who has bookings to come asks through UiAlertDialog (focus on "Keep on");
// switching on, or off with nothing to come, acts at once and the kept toast says what it means (section 10, row 37).
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  UiAlertDialog,
  UiAvatar,
  UiBadge,
  UiButton,
  UiCombobox,
  UiDataState,
  UiDialog,
  UiForm,
  UiInput,
  UiPanel,
  UiSwitch,
  UiTable,
  UiTextarea,
  failureState,
  type UiColumn,
  type UiDataStatus,
} from '@/components/ui'
import { api } from '@/api'
import { __, plural } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { browserZone, canonicalZone, zoneOptions } from '@/lib/zones'
import { loadSetup } from '@/stores/setup'
import { connection } from '@/stores/ui'

// user_enabled 0: their user account is disabled, so they take no bookings (R-07). upcoming: their bookings still to
// come; switching them off keeps those valid (R-08).
interface HostRow {
  name: string
  user: string
  display_name: string
  slug: string
  timezone: string
  is_active: number | boolean
  user_enabled?: number | boolean
  upcoming?: number
  teams?: string[]
}
// admin.list_invite_states (41-api-changes.md, T-19): no address in it; invited_at is null once signed in.
interface InviteState {
  name: string
  signed_in: number
  invited_at: string | null
  can_resend: number
}

const rows = ref<HostRow[]>([])
const invites = ref<Record<string, InviteState>>({})
const photos = ref<Record<string, string>>({})
const loaded = ref(false)
const loading = ref(true)
const error = ref<unknown>(null)
const busy = ref<string | null>(null)

// Loading shows nothing for the first second, then the skeleton (44-ux-spec.md section 6.0).
const slow = ref(false)
let slowTimer: number | undefined
function startSlowTimer() {
  window.clearTimeout(slowTimer)
  slow.value = false
  slowTimer = window.setTimeout(() => (slow.value = true), 1000)
}
onBeforeUnmount(() => window.clearTimeout(slowTimer))

async function loadInvites() {
  try {
    const r = await api.get<InviteState[]>('admin.list_invite_states', {})
    invites.value = Object.fromEntries((Array.isArray(r) ? r : []).filter((s) => s && s.name).map((s) => [s.name, s]))
  } catch {
    // The list still works without the invite words; a later load tries again.
  }
}

async function loadPhotos() {
  try {
    const r = await api.get<{ name: string; photo?: string }[]>('host.list_hosts_for_picker', {})
    photos.value = Object.fromEntries((Array.isArray(r) ? r : []).filter((h) => h && h.name && h.photo).map((h) => [h.name, String(h.photo)]))
  } catch {
    // The initials show instead.
  }
}

let seq = 0
async function load() {
  const my = ++seq
  loading.value = true
  error.value = null
  if (!loaded.value) startSlowTimer()
  try {
    const [r] = await Promise.all([api.get<HostRow[]>('admin.list_hosts', {}), loadInvites(), loadPhotos()])
    if (my === seq) {
      rows.value = Array.isArray(r) ? r : []
      loaded.value = true
    }
  } catch (e) {
    if (my === seq) error.value = e
  } finally {
    if (my === seq) loading.value = false
  }
}
onMounted(load)
// "It loads when you are back online" (section 6.0): a page that never loaded tries again when the link returns.
watch(
  () => connection.offline,
  (off) => {
    if (!off && !loaded.value && !loading.value) load()
  },
)

const state = computed<UiDataStatus>(() => {
  if (loaded.value) return rows.value.length ? 'ready' : 'empty'
  if (error.value) return failureState(error.value)
  return 'loading'
})

// Teams: each name once, at most two, then "+N more" (the full list is the cell's title).
const teamsOf = (h: { teams?: string[] }) => [...new Set((h.teams || []).filter(Boolean))]
function teamsLine(h: { teams?: string[] }) {
  const t = teamsOf(h)
  if (!t.length) return __('No team')
  return t.length <= 2 ? t.join(', ') : __('{0}, {1} +{2} more', [t[0], t[1], t.length - 2])
}

const columns = computed<UiColumn[]>(() => [
  { key: 'person', label: __('Name'), primary: true },
  { key: 'teams', label: __('Teams') },
  { key: 'upcoming', label: __('Upcoming'), num: true },
  { key: 'state', label: __('State') },
  { key: 'actions', label: __('Takes bookings'), action: true, align: 'right' },
])

const signInOff = (h: HostRow) => h.user_enabled === 0 || h.user_enabled === false
const inviteOf = (h: HostRow): InviteState | undefined => {
  const s = invites.value[h.name]
  return s && Number(s.signed_in) === 0 ? s : undefined
}
const signedIn = (h: HostRow) => Number(invites.value[h.name]?.signed_in) === 1
const inviteWords = (s: InviteState) => (s.invited_at ? __('Invited, not signed in yet') : __('Not signed in yet'))

// -- invite (T7: Invite host, Full name, Email, Send invite) --
// "Several people" (owner, 12 Dec 2026): one person per line as "Name <email>", or an email alone (the name is made
// from the address); commas separate people too. Each is invited in turn through admin.invite_host; the dialog then
// says who was invited and why the others were not, and keeps only the lines that failed.
const open = ref(false)
const form = ref({ full_name: '', email: '', timezone: browserZone() })
const mode = ref<'one' | 'many'>('one')
const many = ref('')
const manyError = ref('')
const manyDone = ref<string[]>([])
const manyFailed = ref<string[]>([])
const EMAIL = /^[^\s@<>,]+@[^\s@<>,]+\.[^\s@<>,]+$/
interface Person {
  line: string
  name: string
  email: string
}
/** "Priya Nair <priya@x.com>" or "priya.nair@x.com" -> name and email; an email alone gives "Priya Nair". */
function parsePeople(text: string): { people: Person[]; bad: string[] } {
  const people: Person[] = []
  const bad: string[] = []
  for (const raw of text.split(/[\n,;]+/)) {
    const line = raw.trim()
    if (!line) continue
    const m = line.match(/^(.*?)<\s*([^>]+?)\s*>$/)
    const email = (m ? m[2] : line).trim()
    let name = (m ? m[1] : '').trim().replace(/^["']|["']$/g, '')
    if (!EMAIL.test(email)) {
      bad.push(line)
      continue
    }
    if (!name) name = email.split('@')[0].split(/[._-]+/).filter(Boolean).map((w) => w[0].toUpperCase() + w.slice(1)).join(' ')
    people.push({ line, name, email })
  }
  return { people, bad }
}
const manyCount = computed(() => parsePeople(many.value).people.length)
const sending = ref(false)
const inviteError = ref<unknown>(null)
const inviteFailed = ref('')

function openInvite() {
  form.value = { full_name: '', email: '', timezone: browserZone() }
  many.value = ''
  manyError.value = ''
  manyDone.value = []
  manyFailed.value = []
  inviteError.value = null
  inviteFailed.value = ''
  open.value = true
}
function keepFocus(e: MouseEvent) {
  if (e.button === 0) e.preventDefault()
}
async function inviteMany() {
  manyError.value = ''
  manyDone.value = []
  manyFailed.value = []
  const { people, bad } = parsePeople(many.value)
  if (!people.length && !bad.length) {
    manyError.value = __('Enter at least one email address.')
    return
  }
  sending.value = true
  const keep: string[] = [...bad]
  let mailMissing = false
  for (const b of bad) manyFailed.value.push(__('{0}: not an email address like name@example.com.', [b]))
  for (const p of people) {
    try {
      const r = await api.post<HostRow & { welcome_mail_queued?: boolean }>('admin.invite_host', { email: p.email, full_name: p.name, timezone: form.value.timezone })
      manyDone.value.push(__('{0} <{1}>', [p.name, p.email]))
      if (!r?.welcome_mail_queued) mailMissing = true
    } catch (err) {
      manyFailed.value.push(__('{0}: {1}', [p.email, errorMessage(err)]))
      keep.push(p.line)
    }
  }
  sending.value = false
  many.value = keep.join('\n')
  await load()
  loadSetup({ fresh: true })
  if (mailMissing) toast.warning(__('Invited, but no set-password email was sent because outgoing email is not set up yet.'))
  if (!keep.length) open.value = false
}

async function invite() {
  if (mode.value === 'many') return inviteMany()
  sending.value = true
  inviteError.value = null
  inviteFailed.value = ''
  try {
    const r = await api.post<HostRow & { welcome_mail_queued?: boolean }>('admin.invite_host', {
      email: form.value.email.trim(),
      full_name: form.value.full_name.trim(),
      timezone: form.value.timezone,
    })
    open.value = false
    await load()
    // No success toast: the new row reads "Invited, not signed in yet" (section 10, row 36). The warning stays.
    if (!r?.welcome_mail_queued) toast.warning(__('Invited, but no set-password email was sent because outgoing email is not set up yet.'))
    loadSetup({ fresh: true })
  } catch (err: any) {
    // A refusal that names a field shows by that field (UiForm keeps every typed value); anything else under the fields.
    const fields = err?.data?.fields
    if (fields && typeof fields === 'object' && Object.keys(fields).length) inviteError.value = err
    else inviteFailed.value = __('Not saved. {0}', [errorMessage(err)])
  } finally {
    sending.value = false
  }
}

// -- resend (section 6.8): a polite line in the row says what happened --
const resending = ref<string | null>(null)
const resent = ref<Record<string, string>>({})
const resendFailed = ref<Record<string, string>>({})
const RESEND_CODES = ['RATE_LIMITED', 'NOT_CONFIGURED', 'INVALID', 'NOT_FOUND']

async function resend(h: HostRow) {
  resending.value = h.name
  resent.value = { ...resent.value, [h.name]: '' }
  resendFailed.value = { ...resendFailed.value, [h.name]: '' }
  try {
    const r = await api.post<{ welcome_mail_queued?: boolean }>('admin.resend_invite', { name: h.name })
    if (r?.welcome_mail_queued) resent.value = { ...resent.value, [h.name]: __('Invite email queued again.') }
    else resendFailed.value = { ...resendFailed.value, [h.name]: __('Not sent. Try again in a few minutes.') }
  } catch (e: any) {
    // RATE_LIMITED and NOT_CONFIGURED carry a sentence written for people: show it as the server wrote it.
    const known = e?.code && RESEND_CODES.includes(e.code) && Array.isArray(e.messages) && e.messages.length
    resendFailed.value = { ...resendFailed.value, [h.name]: known ? errorMessage({ messages: e.messages }) : errorMessage(e) }
  } finally {
    resending.value = null
  }
  await loadInvites()
  // When Resend is gone (can_resend turned 0), focus moves to the row's result line instead of the page.
  await nextTick()
  if (!invites.value[h.name] || !Number(invites.value[h.name].can_resend)) {
    document.querySelector<HTMLElement>(`[data-resend-result="${CSS.escape(h.name)}"]`)?.focus()
  }
}

// -- switch on or off --
// Switching off a host with bookings still to come asks first and says those bookings stay (section 9, row 6).
const switchingOff = ref<HostRow | null>(null)
const switchOffOpen = ref(false)
const switchOffError = ref('')
function onSwitch(h: HostRow, active: boolean) {
  if (!active && (h.upcoming || 0) > 0) {
    switchingOff.value = h
    switchOffError.value = ''
    switchOffOpen.value = true
  } else setActive(h, active)
}
const upcomingLine = (n: number) =>
  plural(n, 'Their {0} upcoming booking stays: the invitee can still reschedule or cancel it.', 'Their {0} upcoming bookings stay: invitees can still reschedule or cancel them.')

async function setActive(h: HostRow, active: boolean) {
  busy.value = h.name
  const asked = switchOffOpen.value && switchingOff.value === h
  try {
    const r = await api.post<HostRow>('admin.set_host_active', { name: h.name, active })
    Object.assign(h, { is_active: r?.is_active ?? (active ? 1 : 0), upcoming: r?.upcoming ?? h.upcoming })
    if (asked) switchOffOpen.value = false
    const kept = !active && r?.upcoming ? ' ' + upcomingLine(r.upcoming) : ''
    toast.success(active ? __('{0} is on.', [h.display_name]) : __('{0} is off. Their booking pages show "Page not found".', [h.display_name]) + kept)
  } catch (e) {
    // In the dialog the error shows under its body and the dialog stays open; a switch with no dialog uses a toast.
    if (asked) switchOffError.value = __('Not saved. {0}', [errorMessage(e)])
    else toast.error(__('Not saved. {0}', [errorMessage(e)]))
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div data-testid="page-people">
    <PageHeader
      :title="__('People')"
      :subtitle="__('You set this up for the whole workspace. Invite the people who take bookings, and see who has not signed in yet.')"
      subtitle-testid="people-note"
    >
      <template #actions>
        <UiButton variant="primary" icon="lucide-user-plus" :label="__('Invite host')" data-testid="invite-open" @click="openInvite" />
      </template>
    </PageHeader>

    <UiDataState :state="state" :label="__('People')" :error="error" data-testid="people-state" @retry="load">
      <template #loading>
        <div data-testid="people-loading">
          <span class="sr-only">{{ __('Loading {0}', [__('People')]) }}</span>
          <div v-if="slow" class="rounded-surface border border-line bg-paper-2" aria-hidden="true">
            <div v-for="i in 4" :key="i" class="flex items-center gap-3 border-b border-line px-5 py-3 last:border-b-0">
              <div class="size-8 shrink-0 rounded-full bg-sunk"></div>
              <div class="flex min-w-0 flex-1 flex-col gap-2">
                <div class="h-4 w-40 max-w-full rounded-control bg-sunk"></div>
                <div class="h-3 w-56 max-w-full rounded-control bg-sunk"></div>
              </div>
              <div class="hidden h-5 w-24 rounded-full bg-sunk sm:block"></div>
              <div class="h-6 w-11 rounded-full bg-sunk"></div>
            </div>
          </div>
        </div>
      </template>

      <template #empty>
        <div class="max-w-[30rem] py-6" data-testid="people-empty">
          <h2 class="text-md font-semibold text-ink">{{ __('No hosts yet') }}</h2>
          <p class="mt-1 text-sm text-ink-2">{{ __('Invite the people who take bookings. Each gets an email to set a password.') }}</p>
          <UiButton class="mt-4" variant="secondary" icon="lucide-user-plus" :label="__('Invite host')" data-testid="people-empty-invite" @click="openInvite" />
        </div>
      </template>

      <UiPanel :title="__('Hosts')" flush data-testid="people-list">
        <UiTable :columns="columns" :rows="rows" row-key="name" :hover="false" :caption="__('Hosts')" :row-testid="(h) => 'person-' + h.user">
          <template #cell-person="{ row: h }">
            <!-- A table cell grows to fit its text, so the name block has a maximum width for truncate to work;
                 the zone sits on its own line. Owner screenshot, 12 Dec 2026: the switches were pushed out of the
                 Settings dialog. -->
            <div class="flex min-w-0 max-w-[15rem] items-center gap-3 lg:max-w-[18rem]">
              <UiAvatar :src="photos[h.name]" :name="h.display_name" decorative />
              <div class="min-w-0">
                <div class="truncate font-medium text-ink">{{ h.display_name }}</div>
                <div class="text-sm text-ink-2 [overflow-wrap:anywhere] sm:truncate" :title="h.user">{{ h.user }}</div>
                <div class="text-xs text-ink-2 max-sm:hidden">{{ canonicalZone(h.timezone) }}</div>
              </div>
            </div>
          </template>

          <template #cell-teams="{ row: h }">
            <span class="block max-w-[11rem] text-ink-2" :title="teamsOf(h).join(', ')">{{ teamsLine(h) }}</span>
          </template>

          <template #cell-upcoming="{ row: h }">
            <span class="whitespace-nowrap tabular-nums text-ink-2">{{ __('{0} upcoming', [h.upcoming || 0]) }}</span>
          </template>

          <template #cell-state="{ row: h }">
            <div class="flex flex-col gap-1.5 max-sm:items-end">
              <div class="flex flex-wrap items-center gap-1.5 max-sm:justify-end">
                <UiBadge v-if="inviteOf(h)" tone="info" :data-testid="'invite-state-' + h.name">{{ inviteWords(inviteOf(h)!) }}</UiBadge>
                <UiBadge v-if="!h.is_active" tone="warning">{{ __('Off') }}</UiBadge>
                <UiBadge v-if="signInOff(h)" tone="danger" :data-testid="'signin-off-' + h.user">{{ __('Sign-in off') }}</UiBadge>
                <span v-if="signedIn(h) && h.is_active && !signInOff(h)" class="text-sm text-ink-2">{{ __('Signed in') }}</span>
              </div>
              <p v-if="signInOff(h)" class="max-w-[22rem] text-sm text-ink-2">
                {{ __('Their user account is disabled, so they take no bookings and their pages show Page not found.') }}
              </p>
              <p
                v-if="inviteOf(h) || resent[h.name]"
                role="status"
                tabindex="-1"
                class="text-sm text-ink-2 outline-none empty:hidden"
                :data-resend-result="h.name"
                :data-testid="'invite-resent-' + h.name"
              >{{ resent[h.name] || '' }}</p>
              <p
                v-if="resendFailed[h.name]"
                role="alert"
                class="max-w-[22rem] text-sm font-medium text-danger"
                :data-testid="'invite-resend-error-' + h.name"
              >{{ resendFailed[h.name] }}</p>
            </div>
          </template>

          <template #cell-actions="{ row: h }">
            <div class="flex items-center justify-end gap-2">
              <UiButton
                v-if="inviteOf(h) && Number(inviteOf(h)!.can_resend) === 1"
                variant="quiet"
                size="sm"
                :label="__('Resend')"
                :loading="resending === h.name"
                :loading-text="__('Resending')"
                :aria-label="__('Resend the invite to {0}', [h.display_name])"
                :data-testid="'invite-resend-' + h.name"
                @click="resend(h)"
              />
              <UiSwitch
                :model-value="!!h.is_active"
                :disabled="busy === h.name"
                :aria-label="__('{0} can take bookings', [h.display_name])"
                :data-testid="'active-' + h.user"
                @update:model-value="(v: boolean) => onSwitch(h, v)"
              />
            </div>
          </template>
        </UiTable>
      </UiPanel>
    </UiDataState>

    <UiAlertDialog
      v-model:open="switchOffOpen"
      :title="__('Switch {0} off?', [switchingOff?.display_name || ''])"
      :description="__('They stop taking new bookings, and their booking pages show Page not found.')"
      :confirm-label="__('Switch off')"
      :cancel-label="__('Keep on')"
      :loading="!!switchingOff && busy === switchingOff.name"
      confirm-testid="switch-off-confirm"
      cancel-testid="switch-off-keep"
      data-testid="switch-off-dialog"
      @confirm="switchingOff && setActive(switchingOff, false)"
    >
      <p class="text-sm font-medium text-ink" data-testid="switch-off-upcoming">{{ upcomingLine(switchingOff?.upcoming || 0) }}</p>
      <p v-if="switchOffError" role="alert" class="mt-2 text-sm font-medium text-danger" data-testid="switch-off-error">{{ switchOffError }}</p>
    </UiAlertDialog>

    <UiDialog v-model:open="open" :title="__('Invite a host')" size="md" :show-close="false" data-testid="invite-dialog">
      <UiForm :summary="false" :server-error="inviteError" class="grid gap-4" autocomplete="off" data-testid="invite-form" @submit="invite">
        <template v-if="mode === 'many'">
          <UiTextarea
            v-model="many"
            name="people"
            :rows="5"
            :label="__('People to invite')"
            :help="__('One person per line, like Priya Nair <priya@example.com>. An email alone works too. Commas also separate people.')"
            :error="manyError"
            data-testid="invite-many"
          />
          <div v-if="manyDone.length || manyFailed.length" role="status" class="grid gap-1 text-sm" data-testid="invite-many-result">
            <p v-if="manyDone.length" class="text-ink"><span class="font-medium">{{ plural(manyDone.length, '{0} invited:', '{0} invited:') }}</span> {{ manyDone.join(', ') }}</p>
            <p v-if="manyFailed.length" class="font-medium text-danger">{{ plural(manyFailed.length, '{0} not invited:', '{0} not invited:') }}</p>
            <ul v-if="manyFailed.length" class="list-disc ps-5 text-danger">
              <li v-for="f in manyFailed" :key="f">{{ f }}</li>
            </ul>
          </div>
        </template>
        <UiInput
          v-if="mode === 'one'"
          v-model="form.full_name"
          name="full_name"
          autocomplete="off"
          maxlength="140"
          required
          :required-message="__('Enter their full name.')"
          :label="__('Full name')"
          data-testid="invite-name"
        />
        <UiInput
          v-if="mode === 'one'"
          v-model="form.email"
          name="email"
          type="email"
          autocomplete="off"
          maxlength="140"
          required
          :required-message="__('Enter an email address like name@example.com.')"
          :label="__('Email')"
          data-testid="invite-email"
        />
        <UiCombobox
          v-model="form.timezone"
          :options="zoneOptions(form.timezone)"
          :label="__('Time zone')"
          :clearable="false"
          data-testid="invite-timezone"
          @update:model-value="(v) => v && (form.timezone = String(v))"
        />
        <!-- After the fields, so the dialog still opens on Full name (the timed invite task, T7). -->
        <div>
          <UiButton
            variant="quiet"
            size="sm"
            class="-ms-3"
            :icon="mode === 'one' ? 'lucide-users' : 'lucide-user'"
            :label="mode === 'one' ? __('Invite several people at once') : __('Invite one person')"
            data-testid="invite-mode"
            @click="mode = mode === 'one' ? 'many' : 'one'"
          />
        </div>
        <p class="text-sm text-ink-2">{{ __('They get an email with a link to set a password. They see their own bookings and nothing else.') }}</p>
        <p v-if="inviteFailed" role="alert" class="text-sm font-medium text-danger" data-testid="invite-error">{{ inviteFailed }}</p>
        <div class="mt-2 flex flex-wrap items-center justify-end gap-2">
          <UiButton :label="__('Cancel')" data-testid="invite-cancel" @click="open = false" />
          <!-- mousedown keeps focus in the field: leaving a field checks it again (UiForm), and the message it adds
               would push this button down between press and release, so the click would miss it. -->
          <UiButton
            variant="primary"
            type="submit"
            :loading="sending"
            :label="mode === 'many' && manyCount > 1 ? __('Send {0} invites', [manyCount]) : __('Send invite')"
            data-testid="invite-send"
            @mousedown="keepFocus"
          />
        </div>
      </UiForm>
    </UiDialog>
  </div>
</template>
