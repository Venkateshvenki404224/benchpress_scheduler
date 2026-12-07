<script setup lang="ts">
// Workspace (admin, plan 4.1 T-36): defaults for the whole site (zone, week start, time format, notice, window),
// booking-page privacy and consent, the "Powered by" line, allowed websites (embedding), and (System Managers on demo sites only) the demo data
// panel. The server validates again; hosts get the Not allowed screen from the router and 403 from the API.
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiButton, UiCheckbox, UiCombobox, UiDialog, UiInput, UiPanel, UiSelect, UiSwitch, UiTabs } from '@/components/ui'
import { __ } from '@/i18n'
import { api, ApiError, schedFetcher } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { zoneOptions } from '@/lib/zones'
import { isSystemManager, session } from '@/stores/session'

interface Form {
  default_timezone: string
  week_start: string
  time_format: '12 h' | '24 h'
  default_min_notice_minutes: string
  default_window_days: string
  privacy_policy_url: string
  consent_text: string
  show_powered_by: boolean
  embed_allowed_origins: string
}
const DEFAULTS: Form = {
  default_timezone: 'UTC',
  week_start: 'Monday',
  time_format: '12 h',
  default_min_notice_minutes: '60',
  default_window_days: '30',
  privacy_policy_url: '',
  consent_text: '',
  show_powered_by: true,
  embed_allowed_origins: '',
}

const loading = ref(true)
const loadError = ref<unknown>(null)
const form = ref<Form>({ ...DEFAULTS })
const errors = ref<Partial<Record<keyof Form, string>>>({})
const saving = ref(false)

function normalise(r: Record<string, any> | null | undefined): Form {
  const x = r || {}
  const s = (v: unknown, d = '') => (typeof v === 'string' ? v : v == null ? d : String(v))
  return {
    default_timezone: s(x.default_timezone, DEFAULTS.default_timezone) || DEFAULTS.default_timezone,
    week_start: ['Monday', 'Sunday', 'Saturday'].includes(x.week_start) ? x.week_start : DEFAULTS.week_start,
    time_format: String(x.time_format || '').replace(/\s/g, '') === '24h' ? '24 h' : '12 h',
    default_min_notice_minutes: s(x.default_min_notice_minutes, DEFAULTS.default_min_notice_minutes),
    default_window_days: s(x.default_window_days, DEFAULTS.default_window_days),
    privacy_policy_url: s(x.privacy_policy_url) || s(x.privacy_url),
    consent_text: s(x.consent_text),
    show_powered_by: x.show_powered_by === undefined ? true : !!Number(x.show_powered_by) || x.show_powered_by === true,
    embed_allowed_origins: s(x.embed_allowed_origins),
  }
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    form.value = normalise(await api.get('admin.get_settings'))
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

const ORIGIN = /^https?:\/\/[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:\d{1,5})?$/i
const originLines = (t: string) => t.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)

function validate(): boolean {
  const f = form.value
  const e: Partial<Record<keyof Form, string>> = {}
  if (!f.default_timezone) e.default_timezone = __('Choose a time zone.')
  if (!/^\d{1,6}$/.test(f.default_min_notice_minutes.trim())) e.default_min_notice_minutes = __('Enter a whole number of minutes, 0 or more.')
  if (!/^\d{1,4}$/.test(f.default_window_days.trim()) || Number(f.default_window_days) < 1) e.default_window_days = __('Enter a whole number of days, 1 or more.')
  const url = f.privacy_policy_url.trim()
  if (url && !/^https:\/\/[^\s/]+\.[^\s/]+\S*$/i.test(url)) e.privacy_policy_url = __('Enter a full address starting with https://')
  const bad = originLines(f.embed_allowed_origins).find((o) => !ORIGIN.test(o))
  if (bad) e.embed_allowed_origins = __('"{0}" is not a website address. Use one per line, like https://example.com (no path).', [bad])
  errors.value = e
  return Object.keys(e).length === 0
}

async function save() {
  if (!validate()) {
    toast.error(__('Not saved. Fix the highlighted fields.'))
    return
  }
  const f = form.value
  saving.value = true
  try {
    const saved = await api.post('admin.save_settings', {
      settings: {
        default_timezone: f.default_timezone,
        week_start: f.week_start,
        time_format: f.time_format,
        default_min_notice_minutes: Number(f.default_min_notice_minutes),
        default_window_days: Number(f.default_window_days),
        privacy_policy_url: f.privacy_policy_url.trim(),
        consent_text: f.consent_text.trim(),
        show_powered_by: f.show_powered_by ? 1 : 0,
        embed_allowed_origins: originLines(f.embed_allowed_origins).join('\n'),
      },
    })
    if (saved && typeof saved === 'object') form.value = normalise({ ...f, ...saved, show_powered_by: saved.show_powered_by ?? (f.show_powered_by ? 1 : 0), time_format: saved.time_format ?? f.time_format })
    toast.success(__('Workspace settings saved'))
  } catch (e: any) {
    const fields = e instanceof ApiError ? e.data?.fields : null
    if (fields && typeof fields === 'object') errors.value = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, String(v)]))
    toast.error(__('Not saved. {0}', [errorMessage(e)]))
  } finally {
    saving.value = false
  }
}

const formatTabs = computed(() => [
  { value: '12 h', label: __('12 hour') },
  { value: '24 h', label: __('24 hour') },
])
const weekOptions = computed(() => [
  { value: 'Monday', label: __('Monday') },
  { value: 'Sunday', label: __('Sunday') },
  { value: 'Saturday', label: __('Saturday') },
])
const set = <K extends keyof Form>(k: K, v: Form[K]) => (form.value = { ...form.value, [k]: v })

// Demo data panel: Benchpress staff only (a demo site and a System Manager, decided by the server's demo_allowed).
const showDemo = computed(() => session.demoAllowed && isSystemManager())
const confirmOpen = ref(false)
const withBranding = ref(false)
const resetting = ref(false)
async function resetDemo() {
  resetting.value = true
  try {
    await schedFetcher({ url: 'benchpress_scheduler.demo.load.reset', method: 'POST', params: { with_branding: withBranding.value } })
    confirmOpen.value = false
    toast.success(__('Demo data reset'))
    if (withBranding.value) window.setTimeout(() => window.location.reload(), 800)
    else load()
  } catch (e) {
    toast.error(__('Could not reset. {0}', [errorMessage(e)]))
  } finally {
    resetting.value = false
  }
}
</script>

<template>
  <div data-testid="page-workspace">
    <PageHeader :title="__('Workspace')" :subtitle="__('Settings for the whole workspace')">
      <template #actions>
        <UiButton variant="primary" :label="__('Save')" :loading="saving" :disabled="loading || !!loadError" data-testid="save-workspace" @click="save" />
      </template>
    </PageHeader>
    <StateMessage v-if="loading" state="loading" :rows="6" />
    <StateMessage v-else-if="loadError" state="error" :error="loadError" @retry="load" />
    <div v-else class="grid max-w-3xl gap-4">
      <UiPanel :title="__('Time')">
        <div class="grid gap-4 sm:grid-cols-2">
          <UiCombobox :model-value="form.default_timezone" :options="zoneOptions(form.default_timezone)" :label="__('Default time zone')" :clearable="false" :help="__('Decides what “today” is on the Dashboard, Bookings and Reports for a signed-in person who has no host profile. Hosts and invitees always use their own time zone.')" :error="errors.default_timezone" data-testid="f-timezone" @update:model-value="(v) => v && set('default_timezone', String(v))" />
          <UiSelect :model-value="form.week_start" :options="weekOptions" :label="__('Week starts on')" :help="__('The first day of the week on booking pages, in weekly hours and in weekly booking limits.')" data-testid="f-week-start" @update:model-value="(v) => set('week_start', String(v))" />
          <div>
            <span class="form-label">{{ __('Time format') }}</span>
            <UiTabs :model-value="form.time_format" :tabs="formatTabs" variant="segmented" :ariaLabel="__('Time format')" data-testid="f-time-format" @update:model-value="(v) => set('time_format', String(v) as Form['time_format'])" />
            <p class="form-help">{{ __('For booking pages, emails to invitees, and hosts who have not chosen their own.') }}</p>
          </div>
        </div>
      </UiPanel>

      <UiPanel :title="__('Booking rules')" :subtitle="__('Defaults for new event types')">
        <div class="grid gap-4 sm:grid-cols-2">
          <UiInput :model-value="form.default_min_notice_minutes" :label="__('Minimum notice')" suffix="min" inputmode="numeric" :help="__('How long before a start time people can still book.')" :error="errors.default_min_notice_minutes" data-testid="f-notice" @update:model-value="set('default_min_notice_minutes', $event)" />
          <UiInput :model-value="form.default_window_days" :label="__('Booking window')" suffix="days" inputmode="numeric" :help="__('How far ahead people can book.')" :error="errors.default_window_days" data-testid="f-window" @update:model-value="set('default_window_days', $event)" />
        </div>
      </UiPanel>

      <UiPanel :title="__('Booking pages')" :subtitle="__('What invitees see')">
        <div class="grid gap-4">
          <UiInput :model-value="form.privacy_policy_url" :label="__('Privacy policy address')" type="url" inputmode="url" placeholder="https://example.com/privacy" :error="errors.privacy_policy_url" data-testid="f-privacy" @update:model-value="set('privacy_policy_url', $event)" />
          <div :class="errors.consent_text ? 'has-error' : ''">
            <label for="ws-consent" class="form-label">{{ __('Consent text') }}</label>
            <textarea id="ws-consent" :value="form.consent_text" rows="3" maxlength="500" class="form-input" data-testid="f-consent" @input="set('consent_text', ($event.target as HTMLTextAreaElement).value)"></textarea>
            <p class="form-help">{{ __('When filled in, invitees must tick a box with this text before they book.') }}</p>
            <p v-if="errors.consent_text" class="form-error">{{ errors.consent_text }}</p>
          </div>
          <UiSwitch :model-value="form.show_powered_by" :label="__('Show “Powered by Benchpress Scheduler”')" :help="__('A small line at the bottom of booking pages.')" data-testid="f-powered" @update:model-value="(v) => set('show_powered_by', v)" />
          <div :class="errors.embed_allowed_origins ? 'has-error' : ''">
            <label for="ws-origins" class="form-label">{{ __('Allowed websites') }}</label>
            <textarea id="ws-origins" :value="form.embed_allowed_origins" rows="3" spellcheck="false" autocapitalize="none" placeholder="https://www.example.com" class="form-input font-mono text-sm" data-testid="f-origins" @input="set('embed_allowed_origins', ($event.target as HTMLTextAreaElement).value)"></textarea>
            <p class="form-help" data-testid="origins-help">{{ __('One website per line, like https://www.example.com.') }} {{ __('Only these sites may show your booking page inside their own pages. Empty means no other site can.') }}</p>
            <p v-if="errors.embed_allowed_origins" class="form-error" data-testid="origins-error">{{ errors.embed_allowed_origins }}</p>
          </div>
        </div>
      </UiPanel>

      <UiPanel v-if="showDemo" :title="__('Demo data')" :subtitle="__('Only on demo sites')" data-testid="demo-panel">
        <p class="text-sm text-ink-muted">{{ __('Remove the invented demo hosts, event types and bookings and load them again. Real data is not touched.') }}</p>
        <div class="mt-3"><UiButton variant="outline" icon="lucide-rotate-ccw" :label="__('Reset demo data')" data-testid="demo-reset" @click="confirmOpen = true" /></div>
      </UiPanel>
    </div>

    <UiDialog v-model:open="confirmOpen" :title="__('Reset demo data?')" role="alertdialog" tone="warning" icon="lucide-rotate-ccw" size="sm" data-testid="demo-dialog">
      <p class="text-sm text-ink-muted">{{ __('The demo hosts, event types and bookings are removed and loaded again. Demo sign-ins stay.') }}</p>
      <div class="mt-3"><UiCheckbox v-model="withBranding" :label="__('Also reset the branding to Demo Co')" data-testid="demo-with-branding" /></div>
      <template #actions>
        <button type="button" class="btn btn-outline" @click="confirmOpen = false">{{ __('Cancel') }}</button>
        <UiButton variant="primary" :label="__('Reset')" :loading="resetting" data-testid="demo-confirm" @click="resetDemo" />
      </template>
    </UiDialog>
  </div>
</template>
