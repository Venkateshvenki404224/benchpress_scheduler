<script setup lang="ts">
// Workspace (admin; ux spec 44 section 6.13, plan 40 S-15): defaults for the whole site in one UiForm, one column.
// Panels: Booking pages (week start, time format, default zone), Defaults for new event types (notice, window), What
// invitees see (consent, privacy address, Powered by), Product page (its texts and what "Book a demo" opens, with why
// the button is hidden when it is), Allowed websites (embedding), and (System Managers on demo sites only) Demo data,
// whose reset asks first through UiAlertDialog (section 9, row 13). The subtitle is the one-line admin note (ADM-06). "Save" at the end with "Saved" beside it (workspace-saved), no toast. Errors show by
// their field (UiForm), typed values stay. The server validates again; hosts get /forbidden from the router and 403
// from the API (the forbidden state). The six states go through UiDataState.
// Saved through frappe.client: the Scheduler Settings controller names every wrong field (sched_error data.fields).
// The activity log's days are the Scheduler Job row of Frappe's Log Settings, which only a System Manager may change.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { createDocumentResource, createResource } from 'frappe-ui'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  UiAlertDialog,
  UiButton,
  UiCheckbox,
  UiCombobox,
  UiDataState,
  UiField,
  UiForm,
  UiInput,
  UiLink,
  UiPanel,
  UiRadioGroup,
  UiSelect,
  UiSkeleton,
  UiTextarea,
  UiVisuallyHidden,
  stateOf,
} from '@/components/ui'
import { __, plural } from '@/i18n'
import { api, ApiError, schedFetcher } from '@/api'
import { errorMessage } from '@/lib/errors'
import { getLandingLinkStatus, type LandingLinkStatus } from '@/lib/landingLink'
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
  embed_allowed_origins: string
  log_retention_days: string
  demo_event_type: string
  landing_headline: string
  landing_intro: string
  landing_button_label: string
  landing_show_software: boolean
}
interface EventTypeOption {
  name: string
  title: string
  is_active: number | boolean
  owner_label: string
}
/** UiCombobox reads an empty value as nothing chosen, so None is a value of its own. */
const NO_LINK = 'none'
/** No link was made and nobody chose None: the app still makes one. */
const NOT_MADE = 'not-made'
const SETTINGS = 'Scheduler Settings'
const LOG_SETTINGS = 'Log Settings'
const JOB = 'Scheduler Job'
const DEFAULT_LOG_DAYS = 7

interface LogRow {
  name?: string
  ref_doctype: string
  days: number
}

const settingsDoc = createDocumentResource<Record<string, any>>({ doctype: SETTINGS, name: SETTINGS, auto: false })
const logDoc = createDocumentResource<{ logs_to_clear?: LogRow[] }>({ doctype: LOG_SETTINGS, name: LOG_SETTINGS, auto: false })
const logPermission = createResource<{ has_permission: boolean }>({ url: 'frappe.client.has_permission', method: 'GET' })
/** Log Settings is Frappe's, System Manager only: the activity log field shows only to someone who may change it. */
const canChangeLog = ref(false)

const DEFAULTS: Form = {
  default_timezone: 'UTC',
  week_start: 'Monday',
  time_format: '12 h',
  default_min_notice_minutes: '60',
  default_window_days: '30',
  privacy_policy_url: '',
  consent_text: '',
  embed_allowed_origins: '',
  log_retention_days: '7',
  demo_event_type: NOT_MADE,
  landing_headline: '',
  landing_intro: '',
  landing_button_label: '',
  landing_show_software: true,
}

const loading = ref(true)
const loadError = ref<unknown>(null)
const form = ref<Form | null>(null)
const loaded = ref<Form | null>(null)
const errors = ref<Partial<Record<keyof Form, string>>>({})
const saveError = ref<unknown>(null)
const saving = ref(false)
const status = ref<'idle' | 'saved' | 'error'>('idle')
const state = computed(() => stateOf({ loading: loading.value, data: form.value, error: loadError.value }))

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
    embed_allowed_origins: s(x.embed_allowed_origins),
    log_retention_days: s(x.log_retention_days, DEFAULTS.log_retention_days),
    demo_event_type: s(x.demo_event_type) || (Number(x.demo_link_created) ? NO_LINK : NOT_MADE),
    landing_headline: s(x.landing_headline),
    landing_intro: s(x.landing_intro),
    landing_button_label: s(x.landing_button_label),
    landing_show_software: x.landing_show_software == null ? DEFAULTS.landing_show_software : !!Number(x.landing_show_software),
  }
}

function getLogDays(rows: LogRow[] | undefined): number {
  return Number((rows || []).find((row) => row.ref_doctype === JOB)?.days) || DEFAULT_LOG_DAYS
}

async function loadLogDays(): Promise<number | null> {
  const permission = await logPermission.submit({ doctype: LOG_SETTINGS, docname: LOG_SETTINGS, perm_type: 'write' })
  canChangeLog.value = !!permission?.has_permission
  if (!canChangeLog.value) return null
  await logDoc.reload()
  return getLogDays(logDoc.doc?.logs_to_clear)
}

const eventTypes = ref<EventTypeOption[]>([])
const link = ref<LandingLinkStatus | null>(null)
const linkLoading = ref(false)
async function loadLink() {
  linkLoading.value = true
  try {
    link.value = await getLandingLinkStatus()
  } catch {
    link.value = null
  } finally {
    linkLoading.value = false
  }
}

async function loadEventTypes() {
  eventTypes.value = (await api.get<EventTypeOption[]>('host.list_event_types', { scope: 'all' })) || []
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    const [, logDays] = await Promise.all([
      settingsDoc.reload(),
      loadLogDays(),
      loadEventTypes(),
      loadLink(),
    ])
    form.value = normalise({ ...settingsDoc.doc, log_retention_days: logDays ?? DEFAULT_LOG_DAYS })
    loaded.value = { ...form.value }
    status.value = 'idle'
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

const dirty = computed(() => !!form.value && !!loaded.value && (Object.keys(DEFAULTS) as (keyof Form)[]).some((k) => String(form.value![k]) !== String(loaded.value![k])))
watch(
  form,
  () => {
    if (status.value !== 'idle' && dirty.value) status.value = 'idle'
  },
  { deep: true },
)

const ORIGIN = /^https?:\/\/[a-z0-9]([a-z0-9.-]*[a-z0-9])?(:\d{1,5})?$/i
const originLines = (t: string) => t.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)

function validate(f: Form): Partial<Record<keyof Form, string>> {
  const e: Partial<Record<keyof Form, string>> = {}
  if (!f.default_timezone) e.default_timezone = __('Choose a time zone.')
  if (!/^\d{1,6}$/.test(f.default_min_notice_minutes.trim())) e.default_min_notice_minutes = __('Enter a whole number of minutes, 0 or more.')
  if (!/^\d{1,4}$/.test(f.default_window_days.trim()) || Number(f.default_window_days) < 1) e.default_window_days = __('Enter a whole number of days, 1 or more.')
  const days = f.log_retention_days.trim()
  if (canChangeLog.value && (!/^\d{1,2}$/.test(days) || Number(days) < 1 || Number(days) > 90))
    e.log_retention_days = __('Enter a whole number of days from 1 to 90.')
  const url = f.privacy_policy_url.trim()
  if (url && !/^https:\/\/[^\s/]+\.[^\s/]+\S*$/i.test(url)) e.privacy_policy_url = __('Enter a full address starting with https://')
  const bad = originLines(f.embed_allowed_origins).find((o) => !ORIGIN.test(o))
  if (bad) e.embed_allowed_origins = __('{0} is not a website address. Use one per line, like https://example.com (no path).', [bad])
  return e
}
const fieldErrorCount = computed(() => Object.keys(errors.value).length)

/** Not a kit field, so UiForm cannot focus it. With other fields wrong too, UiForm's summary has the focus. */
async function focusEventTypeError() {
  if (!errors.value.demo_event_type || fieldErrorCount.value > 1) return
  await nextTick()
  document.getElementById('demo-event-type')?.focus()
}

async function save() {
  const f = form.value
  if (!f) return
  saveError.value = null
  errors.value = validate(f)
  if (fieldErrorCount.value) {
    status.value = 'error'
    return
  }
  saving.value = true
  try {
    await settingsDoc.setValue.submit({
      default_timezone: f.default_timezone,
      week_start: f.week_start,
      time_format: f.time_format,
      default_min_notice_minutes: Number(f.default_min_notice_minutes),
      default_window_days: Number(f.default_window_days),
      privacy_policy_url: f.privacy_policy_url.trim(),
      consent_text: f.consent_text.trim(),
      embed_allowed_origins: originLines(f.embed_allowed_origins).join('\n'),
      landing_headline: f.landing_headline.trim(),
      landing_intro: f.landing_intro.trim(),
      landing_button_label: f.landing_button_label.trim(),
      landing_show_software: f.landing_show_software ? 1 : 0,
      // Sent only when changed: the default link may have been made since this page was opened.
      ...(eventTypeChanged.value ? getEventTypeChange(f.demo_event_type) : {}),
    })
    loadLink()
    loadEventTypes().catch(() => {}) // the save went through; the list shown before still works
    const logDays = await saveLogDays(Number(f.log_retention_days))
    form.value = normalise({ ...settingsDoc.doc, log_retention_days: logDays ?? f.log_retention_days })
    loaded.value = { ...form.value }
    status.value = 'saved'
  } catch (e: any) {
    const fields = e instanceof ApiError ? e.data?.fields : null
    if (fields && typeof fields === 'object' && !Array.isArray(fields)) errors.value = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, String(v)]))
    else saveError.value = e
    status.value = 'error'
  } finally {
    saving.value = false
  }
  focusEventTypeError()
}

/** The Scheduler Job row of Log Settings; every other row goes back as it is. */
async function saveLogDays(days: number): Promise<number | null> {
  if (!canChangeLog.value) return null
  const rows = logDoc.doc?.logs_to_clear || []
  if (getLogDays(rows) === days && rows.some((row) => row.ref_doctype === JOB)) return days
  const kept = rows.map((row) => ({ name: row.name, ref_doctype: row.ref_doctype, days: row.ref_doctype === JOB ? days : row.days }))
  if (!kept.some((row) => row.ref_doctype === JOB)) kept.push({ name: undefined, ref_doctype: JOB, days })
  try {
    await logDoc.setValue.submit({ logs_to_clear: kept })
  } catch (e) {
    errors.value = { log_retention_days: errorMessage(e) }
    throw e
  }
  return getLogDays(logDoc.doc?.logs_to_clear)
}
const notSaved = computed(() =>
  fieldErrorCount.value || (saveError.value instanceof ApiError && saveError.value.data?.fields && Object.keys(saveError.value.data.fields).length)
    ? __('Not saved. Fix the fields marked above.')
    : __('Not saved. {0}', [errorMessage(saveError.value)]),
)
const summaryTitle = computed(() => plural(fieldErrorCount.value || 1, __('Not saved: {0} field needs a change'), __('Not saved: {0} fields need a change')))

const formatOptions = computed(() => [
  { value: '12 h', label: __('12 hour') },
  { value: '24 h', label: __('24 hour') },
])
const weekOptions = computed(() => [
  { value: 'Monday', label: __('Monday') },
  { value: 'Saturday', label: __('Saturday') },
  { value: 'Sunday', label: __('Sunday') },
])
const zoneHelp = () =>
  __('For booking pages, emails to invitees, and hosts who have not chosen their own.') +
  ' ' +
  __('Decides what “today” is on the Dashboard, Bookings and Reports for a signed-in person who has no host profile. Hosts and invitees always use their own time zone.')
const set = <K extends keyof Form>(k: K, v: Form[K]) => form.value && (form.value = { ...form.value, [k]: v })

// Product page panel
const eventTypeChanged = computed(() => form.value?.demo_event_type !== loaded.value?.demo_event_type)
const eventTypeLabel = __('"Book a demo" opens')
/** `demo_link_created` tells an empty choice from "none made yet", so a host added later gets no link. */
const getEventTypeChange = (value: string) => (value === NO_LINK ? { demo_event_type: '', demo_link_created: 1 } : { demo_event_type: value })
const eventTypeOptions = computed(() => [
  ...(loaded.value?.demo_event_type === NOT_MADE ? [{ value: NOT_MADE, label: __('Not made yet') }] : []),
  { value: NO_LINK, label: __('None (hide the buttons)') },
  ...eventTypes.value
    .filter((row) => row.is_active || row.name === loaded.value?.demo_event_type)
    .map((row) => ({
      value: row.name,
      label: row.is_active ? `${row.title} · ${row.owner_label}` : __('{0} (off)', [`${row.title} · ${row.owner_label}`]),
    })),
])
function setEventType(value: string | number | null) {
  delete errors.value.demo_event_type
  if (value) set('demo_event_type', String(value))
}
const linkNote = computed(() => {
  if (!link.value) return __('The link status did not load. Reload the page to try again.')
  if (eventTypeChanged.value) return form.value?.demo_event_type === NO_LINK ? __('Save to hide the buttons.') : __('Save to use this event type.')
  const { page_on, state, title, owner, next_owner } = link.value
  if (state === 'off') return __('This event type is off, so the button is hidden. Turn it on or choose another.')
  if (state === 'owner_off') return __('{0} is not taking bookings, so the button is hidden. Choose another event type.', [owner])
  if (state === 'no_hours') return __('{0} has no weekly hours, so the button is hidden. Add hours or choose another event type.', [owner])
  if (state === 'pending' && page_on)
    return next_owner?.has_hours
      ? __('This event type is off, so the button is hidden. Turn it on, and visitors can book {0}. Their name, photo and free times become public.', [owner])
      : __('The button is hidden. {0} adds weekly hours under Availability, then you turn this event type on.', [owner])
  if (!page_on && !next_owner && (state === 'pending' || state === 'missing'))
    return __('No one can take bookings yet. Invite a host and the "Book a demo" link is created for them.')
  if (state === 'pending' && next_owner && !next_owner.has_hours && !next_owner.gets_hours)
    return __('{0} has no weekly hours, so the page will have no button. They add hours under Availability, or you choose another event type.', [next_owner.display_name])
  if (state === 'pending') return __('Ready. It turns on when the product page is turned on.')
  if (state === 'none') return __('The product page shows no "Book a demo" button.')
  if (state === 'missing')
    return page_on
      ? __('No one takes bookings yet. Make yourself a host in Settings or invite someone, and the link is created.')
      : __('The link is created when the product page is turned on.')
  return page_on
    ? __('Visitors book "{0}" with {1}.', [title, owner])
    : __('The product page is off. Visitors will book "{0}" with {1} when it is on.', [title, owner])
})
const linkState = computed(() => (eventTypeChanged.value ? null : link.value?.state))

// Demo data panel: Benchpress staff only (a demo site and a System Manager, decided by the server's demo_allowed).
const showDemo = computed(() => session.demoAllowed && isSystemManager())
const confirmOpen = ref(false)
const withBranding = ref(false)
const resetting = ref(false)
const resetError = ref('')
function askReset() {
  resetError.value = ''
  confirmOpen.value = true
}
async function resetDemo() {
  resetting.value = true
  resetError.value = ''
  try {
    await schedFetcher({ url: 'benchpress_scheduler.demo.load.reset', method: 'POST', params: { with_branding: withBranding.value } })
    confirmOpen.value = false
    // Kept (ux spec 44 section 10, row 31): the reset changes data on other screens; nothing here shows it.
    toast.success(__('Demo data reset'))
    if (withBranding.value) window.setTimeout(() => window.location.reload(), 800)
    else load()
  } catch (e) {
    resetError.value = __('Could not reset. {0}', [errorMessage(e)])
  } finally {
    resetting.value = false
  }
}
</script>

<template>
  <div data-testid="page-workspace">
    <PageHeader :title="__('Workspace')" :subtitle="__('You set this up for the whole workspace. Hosts start from these defaults.')" />

    <UiDataState :state="state" :label="__('Workspace settings')" data-testid="workspace-state" @retry="load">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [__('Workspace')]) }}</UiVisuallyHidden>
        <div class="grid max-w-[45rem] gap-6" aria-hidden="true">
          <UiSkeleton v-for="n in 4" :key="n" :rows="1" height="h-36" :delay="1000" :announce="false" />
        </div>
      </template>

      <UiForm
        v-if="form"
        :errors="errors"
        :server-error="saveError"
        :summary-title="summaryTitle"
        class="grid max-w-[45rem] gap-6"
        data-testid="workspace-form"
        @submit="save"
      >
        <UiPanel :title="__('Booking pages')">
          <div class="grid gap-5">
            <div class="grid gap-5 sm:grid-cols-2">
              <UiSelect
                :model-value="form.week_start"
                :options="weekOptions"
                :label="__('Week starts on')"
                :help="__('The first day of the week on booking pages, in weekly hours and in weekly booking limits.')"
                data-testid="f-week-start"
                @update:model-value="(v) => set('week_start', String(v))"
              />
              <UiRadioGroup
                :model-value="form.time_format"
                :options="formatOptions"
                :label="__('Time format')"
                orientation="horizontal"
                name="time_format"
                data-testid="f-time-format"
                @update:model-value="(v: string) => set('time_format', v as Form['time_format'])"
              />
            </div>
            <UiCombobox
              :model-value="form.default_timezone"
              :options="zoneOptions(form.default_timezone)"
              :label="__('Default time zone')"
              :clearable="false"
              :help="zoneHelp()"
              :error="errors.default_timezone"
              data-testid="f-timezone"
              @update:model-value="(v) => v && set('default_timezone', String(v))"
            />
          </div>
        </UiPanel>

        <UiPanel :title="__('Defaults for new event types')">
          <div class="grid gap-5 sm:grid-cols-2">
            <UiInput
              :model-value="form.default_min_notice_minutes"
              name="default_min_notice_minutes"
              :label="__('Minimum notice')"
              :suffix="__('min')"
              inputmode="numeric"
              class="tabular-nums"
              :help="__('How long before a start time people can still book.')"
              data-testid="f-notice"
              @update:model-value="set('default_min_notice_minutes', $event)"
            />
            <UiInput
              :model-value="form.default_window_days"
              name="default_window_days"
              :label="__('Booking window')"
              :suffix="__('days')"
              inputmode="numeric"
              class="tabular-nums"
              :help="__('How far ahead people can book.')"
              data-testid="f-window"
              @update:model-value="set('default_window_days', $event)"
            />
          </div>
        </UiPanel>

        <!-- Owner, 12 Dec 2026: the Activity log keeps 7 days by default. -->
        <UiPanel :title="__('Activity log')">
          <UiInput
            v-if="canChangeLog"
            :model-value="form.log_retention_days"
            name="log_retention_days"
            :label="__('Keep the activity log for')"
            :suffix="__('days')"
            inputmode="numeric"
            class="max-w-[16rem] tabular-nums"
            :help="__('From 1 to 90 days. Finished entries older than this are removed every day; entries still being sent or retried are kept.')"
            data-testid="f-log-days"
            @update:model-value="set('log_retention_days', $event)"
          />
          <p v-else class="text-sm text-ink-2" data-testid="log-days-staff-only">
            {{ __('Only a System Manager can change how long the activity log is kept.') }}
          </p>
        </UiPanel>

        <UiPanel :title="__('What invitees see')">
          <div class="grid gap-5">
            <UiTextarea
              :model-value="form!.consent_text"
              name="consent_text"
              :label="__('Consent text')"
              optional
              :rows="3"
              maxlength="500"
              :help="__('When filled in, invitees must tick a box with this text before they book.')"
              data-testid="f-consent"
              @update:model-value="set('consent_text', $event)"
            />
            <UiInput
              :model-value="form!.privacy_policy_url"
              name="privacy_policy_url"
              :label="__('Privacy policy address')"
              optional
              inputmode="url"
              autocapitalize="none"
              spellcheck="false"
              placeholder="https://example.com/privacy"
              :help="__('A small line at the bottom of booking pages.')"
              data-testid="f-privacy"
              @update:model-value="set('privacy_policy_url', $event)"
            />
          </div>
        </UiPanel>

        <UiPanel :title="__('Product page')" :subtitle="__('The name and logo come from Branding.')" data-testid="product-page-panel">
          <div class="grid gap-5">
            <div class="grid gap-2">
              <UiCombobox
                id="demo-event-type"
                :model-value="form!.demo_event_type"
                :options="eventTypeOptions"
                :label="eventTypeLabel"
                :clearable="false"
                open-on-click
                :help="__('The event type visitors book from the product page.')"
                :error="errors.demo_event_type"
                data-testid="f-demo-event-type"
                @update:model-value="setEventType"
              />
              <UiSkeleton v-if="linkLoading" :rows="1" height="h-5" :delay="0" data-testid="demo-link-loading" />
              <p v-else role="status" class="text-sm text-ink" data-testid="demo-link-note">
                {{ linkNote }}
                <UiLink v-if="linkState === 'off' || (linkState === 'pending' && link?.page_on)" :to="'/event-types/' + encodeURIComponent(form!.demo_event_type)" data-testid="demo-link-edit">{{ __('Edit event type') }}</UiLink>
                <UiLink v-if="linkState === 'working' && link?.page_on" :href="link.path" external data-testid="demo-link-open">{{ __('Open booking page') }}</UiLink>
              </p>
              <p v-if="link && !linkLoading && !link.page_on" class="text-sm text-ink-2" data-testid="product-page-off">
                <UiLink v-if="isSystemManager()" :to="{ query: { settings: 'system' } }">{{ __('Turn on the product page') }}</UiLink>
                <template v-else>{{ __('A System Manager can turn it on in Settings > System.') }}</template>
              </p>
            </div>
            <UiInput
              :model-value="form!.landing_headline"
              name="landing_headline"
              :label="__('Headline')"
              optional
              maxlength="100"
              :placeholder="__('Scheduling on your own server.')"
              data-testid="f-landing-headline"
              @update:model-value="set('landing_headline', $event)"
            />
            <UiTextarea
              :model-value="form!.landing_intro"
              name="landing_intro"
              :label="__('Intro')"
              optional
              :rows="3"
              maxlength="300"
              :placeholder="__('Booking links and team scheduling. Every booking stays in your database.')"
              data-testid="f-landing-intro"
              @update:model-value="set('landing_intro', $event)"
            />
            <UiInput
              :model-value="form!.landing_button_label"
              name="landing_button_label"
              :label="__('Button label')"
              optional
              maxlength="40"
              :placeholder="__('Book a demo')"
              data-testid="f-landing-button-label"
              @update:model-value="set('landing_button_label', $event)"
            />
            <UiCheckbox
              :model-value="form!.landing_show_software"
              :label="__('Show the price, install and source sections')"
              data-testid="f-landing-show-software"
              @update:model-value="set('landing_show_software', $event === true)"
            />
          </div>
        </UiPanel>

        <!-- 47 host 8: a card title like its three siblings; the field under it is the address list. -->
        <UiPanel :title="__('Allowed websites')">
          <UiField :label="__('Website addresses')" name="embed_allowed_origins" testid="origins" :help="__('One website per line, like https://www.example.com.')">
            <p id="origins-help" class="text-sm text-ink-2" data-testid="origins-help">
              {{ __('Only these sites may show your booking page inside their own pages. Empty means no other site can.') }}
            </p>
            <UiTextarea
              :model-value="form!.embed_allowed_origins"
              :rows="3"
              spellcheck="false"
              autocapitalize="none"
              placeholder="https://www.example.com"
              class="font-mono"
              aria-describedby="origins-help"
              data-testid="f-origins"
              @update:model-value="set('embed_allowed_origins', $event)"
            />
          </UiField>
        </UiPanel>

        <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
          <UiButton type="submit" variant="primary" :label="__('Save')" :loading="saving" data-testid="save-workspace" />
          <p role="status" aria-live="polite" class="min-w-0 text-sm" data-testid="workspace-status">
            <span v-if="saving" class="sr-only">{{ __('Saving') }}</span>
            <span v-else-if="status === 'saved'" class="inline-flex items-center gap-1.5 text-ink-2" data-testid="workspace-saved"
              ><span class="lucide-check size-4 shrink-0 text-ok" aria-hidden="true"></span>{{ __('Saved') }}</span
            >
            <span v-else-if="status === 'error'" class="inline-flex items-start gap-1.5 font-medium text-danger" data-testid="workspace-not-saved"
              ><span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span>{{ notSaved }}</span
            >
            <span v-else-if="dirty" class="text-ink-2" data-testid="workspace-unsaved">{{ __('Unsaved changes') }}</span>
          </p>
        </div>

        <UiPanel v-if="showDemo" :title="__('Demo data')" :subtitle="__('Only on demo sites')" data-testid="demo-panel">
          <p class="text-sm text-ink-2">{{ __('Remove the invented demo hosts, event types and bookings and load them again. Real data is not touched.') }}</p>
          <div class="mt-4"><UiButton variant="danger" icon="lucide-rotate-ccw" :label="__('Reset demo data')" data-testid="demo-reset" @click="askReset" /></div>
        </UiPanel>
      </UiForm>
    </UiDataState>

    <UiAlertDialog
      v-model:open="confirmOpen"
      :title="__('Reset demo data?')"
      :description="__('The invented demo hosts, event types and bookings are removed and loaded again. Real data and demo sign-ins stay.')"
      :confirm-label="__('Reset demo data')"
      :cancel-label="__('Keep current data')"
      :loading="resetting"
      confirm-testid="demo-confirm"
      cancel-testid="demo-keep"
      data-testid="demo-dialog"
      @confirm="resetDemo"
    >
      <UiCheckbox v-model="withBranding" :label="__('Also reset the branding to the demo brand')" data-testid="demo-with-branding" />
      <p v-if="resetError" role="alert" class="mt-3 text-sm font-medium text-danger" data-testid="demo-error">{{ resetError }}</p>
    </UiAlertDialog>
  </div>
</template>
