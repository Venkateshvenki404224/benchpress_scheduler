<script setup lang="ts">
// Settings (plan 4.1, T-29): my profile, time zone and time format, my calendars and my mailbox. The calendar and
// mailbox rows show the state the API reports (never a made-up "connected"); connecting happens on Integrations.
// An admin with no host profile (for example the site's Administrator) has nothing to edit here: instead of the
// server's "no host profile" error they get a note, Open People, and (not for Administrator) Make me a host.
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import ProfileForm, { type ProfileData } from '@/components/host/ProfileForm.vue'
import CalendarSelect from '@/components/host/integrations/CalendarSelect.vue'
import { UiBadge, UiButton, UiCombobox, UiPanel, UiTabs } from '@/components/ui'
import { __ } from '@/i18n'
import { api, ApiError } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { zoneOptions } from '@/lib/zones'
import { isAdmin, session } from '@/stores/session'

interface Profile extends ProfileData {
  timezone: string
  time_format: string
}
interface Card {
  provider: string
  scope?: string
  parts: string[]
  state: string
  account_label: string
  reason: string
  calendars?: { id: string; name: string; check_conflicts: number | boolean; is_destination: number | boolean }[]
}
interface Mail {
  state: string
  address?: string
  line: string
}

const loading = ref(true)
const loadError = ref<unknown>(null)
const form = ref<Profile | null>(null)
const errors = ref<Record<string, string>>({})
const saving = ref(false)
const cards = ref<Card[]>([])
const mail = ref<Mail | null>(null)
const intError = ref<unknown>(null)

// The server stores '12 h' / '24 h'; the switch uses '12h' / '24h' (the server accepts both on save).
const fmt = (v?: string) => ((v || '').replace(/\s/g, '') === '24h' ? '24h' : '12h')

const noHost = !session.host && isAdmin()
const canBecomeHost = noHost && session.user !== 'Administrator'
const becoming = ref(false)

async function makeMeHost() {
  becoming.value = true
  try {
    await api.post('admin.make_me_host', {})
    toast.success(__('You are now a host'))
    window.location.reload() // the page boot carries the new host profile
  } catch (e) {
    toast.error(errorMessage(e))
    becoming.value = false
  }
}

async function load() {
  if (noHost) {
    loading.value = false
    return
  }
  loading.value = true
  loadError.value = null
  try {
    const p = await api.get<Profile>('host.get_profile')
    form.value = Object.assign({ display_name: '', slug: '', photo: '', bio: '', timezone: 'UTC' }, p, { time_format: fmt(p?.time_format) })
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
  try {
    const r = await api.get<{ cards: Card[]; mail: Mail }>('integrations.get_cards')
    // Only the person's own calendars: an admin also gets the workspace cards of the same services (the keys),
    // which are not calendars of theirs and would list each service twice.
    cards.value = (r?.cards || []).filter((c) => c.parts.includes('calendar') && (c.scope || 'host') === 'host')
    mail.value = r?.mail || null
    intError.value = null
  } catch (e) {
    intError.value = e
  }
}
onMounted(load)

async function save() {
  if (!form.value) return
  errors.value = {}
  if (!form.value.display_name.trim()) {
    errors.value = { display_name: __('Enter your name.') }
    return
  }
  if (!/^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$/.test(form.value.slug)) {
    errors.value = { slug: __('Use 3 to 50 lower-case letters, numbers and hyphens, not starting or ending with a hyphen.') }
    return
  }
  saving.value = true
  try {
    const saved = await api.post<Profile>('host.save_profile', { profile: { ...form.value } })
    form.value = { ...form.value, ...saved, time_format: fmt(saved?.time_format) }
    toast.success(__('Settings saved'))
  } catch (e: any) {
    const msg = errorMessage(e)
    const fields = e instanceof ApiError ? e.data?.fields : null
    if (fields && typeof fields === 'object') errors.value = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, String(v)]))
    else if (/slug|link|taken|reserved/i.test(msg)) errors.value = { slug: msg }
    toast.error(__('Not saved. {0}', [msg]))
  } finally {
    saving.value = false
  }
}

const formatTabs = computed(() => [
  { value: '12h', label: __('12 hour') },
  { value: '24h', label: __('24 hour') },
])
const PROVIDER = { google: 'Google Calendar', zoho: 'Zoho Calendar' } as Record<string, string>
const STATE: Record<string, { label: string; variant: string }> = {
  connected: { label: __('Connected'), variant: 'success' },
  not_connected: { label: __('Not connected'), variant: 'neutral' },
  not_configured: { label: __('Not set up yet'), variant: 'neutral' },
  needs_reauth: { label: __('Reconnect needed'), variant: 'warning' },
  error: { label: __('Error'), variant: 'danger' },
}
const stateOf = (s: string) => STATE[s] || { label: s, variant: 'neutral' }
</script>

<template>
  <div data-testid="page-settings">
    <PageHeader :title="__('Settings')" :subtitle="__('Your profile and preferences')" />
    <section
      v-if="noHost"
      class="flex max-w-3xl flex-wrap items-start gap-3 rounded-md border border-bc-info-line bg-bc-info-bg p-4 text-sm text-bc-info-ink"
      data-testid="settings-no-host"
    >
      <span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
      <div class="min-w-0 flex-1">
        <p class="font-bold">{{ __('You do not take bookings with this account') }}</p>
        <p>{{ __('Settings holds the profile of a person who takes bookings: their name, booking link, time zone and calendars. {0} has no host profile, so there is nothing to set here.', [session.fullName || session.user]) }}</p>
        <p v-if="canBecomeHost">{{ __('To take bookings yourself, click Make me a host.') }}</p>
        <p v-else>{{ __('To take bookings yourself, invite yourself from People with your own email address and sign in as that person.') }}</p>
      </div>
      <div class="flex shrink-0 gap-2">
        <UiButton v-if="canBecomeHost" variant="primary" :label="__('Make me a host')" :loading="becoming" data-testid="make-me-host" @click="makeMeHost" />
        <RouterLink to="/people" class="btn btn-outline max-lg:min-h-11" data-testid="settings-no-host-people">{{ __('Open People') }}</RouterLink>
      </div>
    </section>
    <StateMessage v-else-if="loading" state="loading" :rows="6" />
    <StateMessage v-else-if="loadError || !form" state="error" :error="loadError" @retry="load" />
    <div v-else class="grid max-w-3xl gap-4">
      <UiPanel :title="__('Profile')">
        <ProfileForm v-model="form as any" :errors="errors" />
      </UiPanel>

      <UiPanel :title="__('Time')">
        <div class="grid gap-4 sm:grid-cols-2">
          <UiCombobox v-model="form.timezone" :options="zoneOptions(form.timezone)" :label="__('Time zone')" :clearable="false" data-testid="f-timezone" @update:model-value="(v) => v && form && (form.timezone = String(v))" />
          <div>
            <span class="form-label">{{ __('Time format') }}</span>
            <UiTabs :model-value="form.time_format" :tabs="formatTabs" variant="segmented" :ariaLabel="__('Time format')" data-testid="f-time-format" @update:model-value="form.time_format = String($event)" />
          </div>
        </div>
        <template #footer>
          <div class="flex justify-end"><UiButton variant="primary" :label="__('Save')" :loading="saving" data-testid="save-settings" @click="save" /></div>
        </template>
      </UiPanel>

      <UiPanel :title="__('My calendars')" :subtitle="__('Busy times here block your booking page')">
        <StateMessage v-if="intError" state="error" :error="intError" @retry="load" />
        <p v-else-if="!cards.length" class="text-sm text-ink-muted" data-testid="no-calendars">{{ __('No calendar service is available yet.') }}</p>
        <ul v-else class="divide-y divide-line" data-testid="my-calendars">
          <li v-for="c in cards" :key="c.provider" class="flex flex-wrap items-center gap-3 py-3" :data-testid="'cal-' + c.provider">
            <span class="lucide-calendar size-5 text-ink-muted" aria-hidden="true"></span>
            <div class="min-w-0 flex-1">
              <p class="font-semibold text-ink">{{ PROVIDER[c.provider] || c.provider }}</p>
              <p v-if="c.account_label || c.reason" class="truncate text-sm text-ink-muted">{{ c.account_label || c.reason }}</p>
            </div>
            <UiBadge :tone="stateOf(c.state).variant" :label="stateOf(c.state).label" />
            <CalendarSelect
              v-if="c.state === 'connected' && c.calendars?.length"
              class="w-full"
              :provider="c.provider"
              :calendars="c.calendars"
              @saved="(card: Card) => (cards = cards.map((x) => (x.provider === card.provider ? { ...x, ...card } : x)))"
            />
          </li>
        </ul>
        <p class="mt-3 text-sm"><RouterLink to="/integrations" class="text-primary hover:underline" data-testid="goto-integrations">{{ __('Manage connections') }}</RouterLink></p>
      </UiPanel>

      <UiPanel :title="__('My mailbox')" :subtitle="__('Where booking emails come from')">
        <StateMessage v-if="intError" state="error" :error="intError" @retry="load" />
        <p v-else-if="mail" class="text-sm text-ink" data-testid="mail-line">{{ mail.line }}<span v-if="mail.address" class="font-semibold"> {{ mail.address }}</span></p>
        <p v-else class="text-sm text-ink-muted">{{ __('Not available.') }}</p>
      </UiPanel>
    </div>
  </div>
</template>
