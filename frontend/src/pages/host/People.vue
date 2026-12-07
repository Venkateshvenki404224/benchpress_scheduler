<script setup lang="ts">
// People (T-44, admin only): every host profile, invite a host by email, switch a host on or off.
// The server holds the rules: an invited user gets the Scheduler Host role only (admin.invite_host), and every
// method answers 403 to anyone who is not a workspace admin. A host never sees this screen (router meta.admin).
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiBadge, UiButton, UiCombobox, UiDialog, UiInput, UiPanel, UiSwitch } from '@/components/ui'
import { api, ApiError } from '@/api'
import { __, plural } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { browserZone, canonicalZone, zoneOptions } from '@/lib/zones'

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
  teams?: any[]
}
const rows = ref<HostRow[]>([])
const loading = ref(true)
const error = ref<any>(null)
const forbidden = computed(() => error.value?.status === 403)
const busy = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const r = await api.get<HostRow[]>('admin.list_hosts', {})
    rows.value = Array.isArray(r) ? r : []
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

// -- invite --
const open = ref(false)
const form = ref({ email: '', full_name: '', timezone: browserZone() })
const errors = ref<Record<string, string>>({})
const sending = ref(false)

function openInvite() {
  form.value = { email: '', full_name: '', timezone: browserZone() }
  errors.value = {}
  open.value = true
}
async function invite() {
  const e: Record<string, string> = {}
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.value.email.trim())) e.email = __('Enter a valid email address.')
  if (!form.value.full_name.trim()) e.full_name = __('Enter their full name.')
  errors.value = e
  if (Object.keys(e).length) return
  sending.value = true
  try {
    const r = await api.post<HostRow & { welcome_mail_queued?: boolean }>('admin.invite_host', {
      email: form.value.email.trim(),
      full_name: form.value.full_name.trim(),
      timezone: form.value.timezone,
    })
    open.value = false
    await load()
    if (r?.welcome_mail_queued) toast.success(__('Invited. A mail with a link to set a password is on its way.'))
    else toast.warning(__('Invited, but no set-password mail was sent because outgoing email is not set up yet.'))
  } catch (err: any) {
    const fields = err instanceof ApiError ? err.data?.fields : null
    if (fields && typeof fields === 'object') errors.value = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, String(v)]))
    else if (err?.status === 403) toast.error(__('Not allowed.'))
    else errors.value = { email: errorMessage(err) }
  } finally {
    sending.value = false
  }
}

// Switching off a host with bookings still to come asks first and says those bookings stay.
const switchingOff = ref<HostRow | null>(null)
function onSwitch(h: HostRow, active: boolean) {
  if (!active && (h.upcoming || 0) > 0) switchingOff.value = h
  else setActive(h, active)
}
const upcomingLine = (n: number) =>
  plural(n, 'Their {0} upcoming booking stays: the invitee can still reschedule or cancel it.', 'Their {0} upcoming bookings stay: invitees can still reschedule or cancel them.')

async function setActive(h: HostRow, active: boolean) {
  busy.value = h.name
  switchingOff.value = null
  try {
    const r = await api.post<HostRow>('admin.set_host_active', { name: h.name, active })
    Object.assign(h, { is_active: r?.is_active ?? (active ? 1 : 0), upcoming: r?.upcoming ?? h.upcoming })
    const kept = !active && r?.upcoming ? ' ' + upcomingLine(r.upcoming) : ''
    toast.success(active ? __('{0} is on.', [h.display_name]) : __('{0} is off. Their booking pages show "Page not found".', [h.display_name]) + kept)
  } catch (e) {
    toast.error(__('Not saved. {0}', [errorMessage(e)]))
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div data-testid="page-people">
    <PageHeader :title="__('People')" :subtitle="__('Invite and switch off hosts')">
      <template #actions>
        <UiButton variant="primary" icon="lucide-user-plus" :label="__('Invite a host')" data-testid="invite-open" @click="openInvite" />
      </template>
    </PageHeader>
    <StateMessage v-if="loading" state="loading" :rows="3" />
    <StateMessage v-else-if="forbidden" state="empty" :message="__('Not allowed.')" />
    <StateMessage v-else-if="error" state="error" :error="error" @retry="load" />
    <StateMessage v-else-if="!rows.length" state="empty" :message="__('No hosts yet. Invite the first one.')" data-testid="people-empty" />
    <UiPanel v-else :title="__('Hosts')" data-testid="people-list">
      <ul class="divide-y divide-line">
        <li v-for="h in rows" :key="h.name" class="flex flex-wrap items-center gap-3 py-3" :data-testid="'person-' + h.user">
          <div class="min-w-0 flex-1">
            <div class="flex items-center gap-2">
              <span class="truncate font-semibold text-ink">{{ h.display_name }}</span>
              <UiBadge v-if="!h.is_active" tone="warning">{{ __('Off') }}</UiBadge>
              <UiBadge v-if="h.user_enabled === 0 || h.user_enabled === false" tone="danger" :data-testid="'signin-off-' + h.user">{{ __('Sign-in off') }}</UiBadge>
            </div>
            <p v-if="h.user_enabled === 0 || h.user_enabled === false" class="text-xs text-ink-muted">{{ __('Their user account is disabled, so they take no bookings and their pages show "Page not found".') }}</p>
            <div class="truncate text-sm text-ink-muted">{{ h.user }} · {{ canonicalZone(h.timezone) }}</div>
          </div>
          <UiSwitch
            :model-value="!!h.is_active"
            :disabled="busy === h.name"
            :aria-label="__('{0} can take bookings', [h.display_name])"
            :data-testid="'active-' + h.user"
            @update:model-value="(v: boolean) => onSwitch(h, v)"
          />
        </li>
      </ul>
    </UiPanel>

    <UiDialog
      :open="!!switchingOff"
      :title="__('Switch {0} off?', [switchingOff?.display_name || ''])"
      size="sm"
      tone="warning"
      icon="lucide-user-x"
      data-testid="switch-off-dialog"
      @update:open="(v: boolean) => !v && (switchingOff = null)"
    >
      <p class="text-sm text-ink-muted">{{ __('They stop taking new bookings and their booking pages show "Page not found".') }}</p>
      <p class="mt-2 text-sm font-semibold text-ink" data-testid="switch-off-upcoming">{{ upcomingLine(switchingOff?.upcoming || 0) }}</p>
      <template #actions>
        <UiButton :label="__('Keep on')" @click="switchingOff = null" />
        <UiButton variant="primary" :label="__('Switch off')" data-testid="switch-off-confirm" @click="switchingOff && setActive(switchingOff, false)" />
      </template>
    </UiDialog>

    <UiDialog v-model:open="open" :title="__('Invite a host')" data-testid="invite-dialog">
      <form class="grid gap-4" novalidate @submit.prevent="invite">
        <UiInput v-model="form.email" type="email" autocomplete="off" :label="__('Email')" :error="errors.email" data-testid="invite-email" />
        <UiInput v-model="form.full_name" autocomplete="off" :label="__('Full name')" :error="errors.full_name" data-testid="invite-name" />
        <UiCombobox v-model="form.timezone" :options="zoneOptions(form.timezone)" :label="__('Time zone')" :clearable="false" data-testid="invite-timezone" @update:model-value="(v) => v && (form.timezone = String(v))" />
        <p class="text-sm text-ink-muted">{{ __('They get a mail with a link to set a password. They can use their own bookings and nothing else.') }}</p>
        <div class="flex justify-end gap-2">
          <UiButton :label="__('Cancel')" @click="open = false" />
          <UiButton variant="primary" type="submit" :loading="sending" :label="__('Send invite')" data-testid="invite-send" />
        </div>
      </form>
    </UiDialog>
  </div>
</template>
