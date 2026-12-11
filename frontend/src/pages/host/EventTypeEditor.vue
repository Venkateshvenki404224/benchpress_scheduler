<script setup lang="ts">
// Event type editor (plan 4.1, design notes 4.4): six tabs on one form, a sticky head with Preview and Save/Create,
// an unsaved-changes guard, server errors beside their field, and a toast for every save.
// The form is the plan 2.3 field set (components/host/eventtype/model.ts). A template (?template=id) only fills the
// form: nothing is saved until Create. `?tab=` selects the tab.
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { UiButton, UiDialog, UiTabs, type UiTab } from '@/components/ui'
import DetailsTab, { type TeamLite } from '@/components/host/eventtype/DetailsTab.vue'
import LimitsTab from '@/components/host/eventtype/LimitsTab.vue'
import LocationTab, { type LocationOption } from '@/components/host/eventtype/LocationTab.vue'
import QuestionEditor from '@/components/host/eventtype/QuestionEditor.vue'
import TeamTab, { type PickerHost } from '@/components/host/eventtype/TeamTab.vue'
import ShareTab from '@/components/host/eventtype/ShareTab.vue'
import { session } from '@/stores/session'
import {
  blankForm,
  fromServer,
  ownableTeams,
  kindLabel,
  previewPath,
  serverFieldErrors,
  tabOf,
  toPayload,
  validate,
  TEAM_KINDS,
  type EventTypeForm,
  type FieldErrors,
  type TabKey,
} from '@/components/host/eventtype/model'
import { findTemplate } from '@/lib/templates'
import { __, plural } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'

const route = useRoute()
const router = useRouter()

const form = reactive<EventTypeForm>(blankForm())
const snapshot = ref(JSON.stringify(form))
const errors = ref<FieldErrors>({})
const attempted = ref(false)
const loading = ref(true)
const loadError = ref<unknown>(null)
const saving = ref(false)
const notice = ref('')

const teams = ref<TeamLite[]>([])
const schedules = ref<{ value: string; label: string }[]>([])
const locationOptions = ref<LocationOption[]>([])
const locationError = ref(false)
const pickable = ref<PickerHost[]>([])
const ruleText = ref('')

const editName = computed(() => (route.params.name ? String(route.params.name) : ''))
const isNew = computed(() => !form.name)
const dirty = computed(() => JSON.stringify(form) !== snapshot.value)
const isTeam = computed(() => form.owner_kind === 'Team')

function setForm(next: EventTypeForm, markClean = true) {
  Object.assign(form, next)
  if (markClean) snapshot.value = JSON.stringify(form)
}

// ---- tabs ----
const TAB_KEYS: TabKey[] = ['details', 'limits', 'location', 'questions', 'team', 'share']
const tab = ref<TabKey>('details')
function readTab() {
  const t = String(route.query.tab || '')
  tab.value = (TAB_KEYS as string[]).includes(t) ? (t as TabKey) : 'details'
}
function setTab(v: string) {
  tab.value = v as TabKey
  router.replace({ query: { ...route.query, tab: v === 'details' ? undefined : v } })
}
const tabErrors = computed(() => {
  const s = new Set<TabKey>()
  for (const k of Object.keys(errors.value)) s.add(tabOf(k))
  return s
})
const tabs = computed<UiTab[]>(() => [
  { value: 'details', label: __('Details'), error: tabErrors.value.has('details') },
  { value: 'limits', label: __('Availability and limits'), error: tabErrors.value.has('limits') },
  { value: 'location', label: __('Location'), error: tabErrors.value.has('location') },
  { value: 'questions', label: __('Questions'), count: form.questions.length || undefined, error: tabErrors.value.has('questions') },
  { value: 'team', label: __('Team'), hidden: !isTeam.value, error: tabErrors.value.has('team') },
  { value: 'share', label: __('Share'), disabled: isNew.value, disabledReason: __('Save first'), error: false },
])
watch(isTeam, (t) => {
  if (!t && tab.value === 'team') setTab('details')
})

// ---- loading ----
async function loadSupport() {
  const [t, s, l, h] = await Promise.allSettled([
    api.get<TeamLite[]>('host.list_teams'),
    api.get<{ name: string; title?: string }[]>('host.list_schedules'),
    api.get<LocationOption[]>('integrations.get_location_options'),
    api.get<PickerHost[]>('host.list_hosts_for_picker'),
  ])
  teams.value = t.status === 'fulfilled' && Array.isArray(t.value) ? t.value : []
  schedules.value = s.status === 'fulfilled' && Array.isArray(s.value) ? s.value.map((x) => ({ value: x.name, label: x.title || x.name })) : []
  locationError.value = l.status === 'rejected'
  locationOptions.value = l.status === 'fulfilled' && Array.isArray(l.value) ? l.value : []
  pickable.value = h.status === 'fulfilled' && Array.isArray(h.value) ? h.value : []
}

async function loadRule() {
  ruleText.value = ''
  if (!isTeam.value || !form.team) return
  try {
    const r = await api.get<{ rule_text?: string }>('host.get_team_counts', { name: form.team, days: 30 })
    ruleText.value = r?.rule_text || ''
  } catch {
    ruleText.value = ''
  }
}

async function load() {
  loading.value = true
  loadError.value = null
  errors.value = {}
  attempted.value = false
  notice.value = ''
  try {
    const support = loadSupport()
    if (editName.value) {
      const rec = await api.get<Record<string, any>>('host.get_event_type', { name: editName.value })
      await support
      setForm(fromServer(rec))
    } else {
      await support
      const base = blankForm()
      base.slug_auto = true // derived from the title until the host edits the link field (model.ts sendsSlug)
      try {
        const d = await api.get<{ min_notice_minutes?: number; window_days?: number }>('host.get_event_defaults')
        if (Number.isFinite(Number(d?.min_notice_minutes))) base.min_notice_minutes = Number(d.min_notice_minutes)
        if (Number.isFinite(Number(d?.window_days))) base.window_days = Number(d.window_days)
      } catch {
        /* keep the built-in 60 and 30 */
      }
      const tpl = findTemplate(String(route.query.template || ''))
      if (tpl) {
        const f = { ...base, ...JSON.parse(JSON.stringify(tpl.form)) } as EventTypeForm
        if (tpl.needsTeam) {
          const own = ownableTeams(teams.value)
          if (own.length) {
            f.owner_kind = 'Team'
            f.team = own[0].name
          } else {
            f.owner_kind = 'Host'
            f.kind = 'One-on-one'
            notice.value = teams.value.length
              ? __('This template is for a team. Only a team manager or an admin can make team event types, so it starts as one-on-one.')
              : __('This template is for a team. You are not in a team yet, so it starts as one-on-one.')
          }
        } else {
          f.owner_kind = 'Host'
        }
        setForm(f)
      } else {
        setForm(base)
      }
    }
    readTab()
    if (isNew.value && tab.value === 'share') tab.value = 'details'
    await loadRule()
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(editName, (n, o) => {
  // Moving from "new" to the saved record keeps the form (save() sets it); any other change reloads.
  if (n && n === form.name) return
  if (n !== o) load()
})
watch(() => [form.team, form.kind], loadRule)
watch(() => route.query.tab, readTab)

// ---- errors shown beside fields ----
watch(
  form,
  () => {
    if (attempted.value) errors.value = validate(form)
  },
  { deep: true },
)

// ---- save ----
async function save() {
  if (saving.value) return
  attempted.value = true
  const local = validate(form)
  errors.value = local
  const keys = Object.keys(local)
  if (keys.length) {
    const first = TAB_KEYS.find((t) => keys.some((k) => tabOf(k) === t))
    if (first) setTab(first)
    toast.error(__('Fix the highlighted fields.'))
    return
  }
  saving.value = true
  const creating = isNew.value
  try {
    const rec = await api.post<Record<string, any>>('host.save_event_type', { event_type: toPayload(form) })
    const saved = fromServer(rec)
    setForm(saved)
    errors.value = {}
    attempted.value = false
    toast.success(creating ? __('{0} created', [saved.title || form.title]) : __('Saved'))
    if (creating && saved.name) {
      guardOff = true
      await router.replace({ path: '/event-types/' + encodeURIComponent(saved.name), query: route.query.tab ? { tab: String(route.query.tab) } : {} })
      guardOff = false
    }
  } catch (e) {
    const fe = serverFieldErrors(e)
    if (Object.keys(fe).length) {
      errors.value = fe
      const first = TAB_KEYS.find((t) => Object.keys(fe).some((k) => tabOf(k) === t))
      if (first) setTab(first)
    }
    toast.error(errorMessage(e))
  } finally {
    saving.value = false
  }
}

const preview = () => window.open(previewPath(form.url), '_blank', 'noopener')

// ---- unsaved-changes guard ----
let guardOff = false
const leaveOpen = ref(false)
let leaveResolve: ((ok: boolean) => void) | null = null
function askLeave(): Promise<boolean> {
  leaveOpen.value = true
  return new Promise((resolve) => (leaveResolve = resolve))
}
function answerLeave(ok: boolean) {
  leaveOpen.value = false
  leaveResolve?.(ok)
  leaveResolve = null
}
onBeforeRouteLeave(() => {
  if (guardOff || !dirty.value) return true
  return askLeave()
})
function beforeUnload(e: BeforeUnloadEvent) {
  if (dirty.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}
onMounted(() => window.addEventListener('beforeunload', beforeUnload))
onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))

// ---- preview card ----
const locationLabel = computed(() => ({ Jitsi: __('Jitsi video'), 'Custom link': __('Custom link'), Phone: __('Phone call'), 'In person': __('In person'), 'Google Meet': __('Google Meet'), 'Zoho Meeting': __('Zoho Meeting') })[form.location_type as string] || form.location_type)
const previewTimes = computed(() => {
  const h12 = (session.host?.time_format || session.settings?.time_format || '12h') !== '24h'
  return [[9, 0], [9, 30], [10, 0]].map(([h, m]) => new Intl.DateTimeFormat('en-US', { timeZone: 'UTC', hour: 'numeric', minute: '2-digit', hour12: h12 }).format(new Date(Date.UTC(2030, 0, 1, h, m))))
})
const pageTitle = computed(() => (isNew.value ? __('New event type') : form.title || __('Event type')))
const showTeamHint = computed(() => isTeam.value && TEAM_KINDS.includes(form.kind) && !form.hosts.length)
</script>

<template>
  <StateMessage v-if="loading" state="loading" :rows="6" data-testid="editor-loading" />
  <template v-else-if="loadError">
    <PageHeader :title="__('Event type')" :back="{ label: __('Event types'), to: '/event-types' }" />
    <StateMessage state="error" :error="loadError" data-testid="editor-error" @retry="load" />
  </template>
  <template v-else>
    <div class="sticky top-14 z-20 -mx-1 bg-canvas px-1 pb-1 pt-4" data-testid="editor-head">
      <PageHeader :title="pageTitle" :back="{ label: __('Event types'), to: '/event-types', testid: 'back' }">
        <template #actions>
          <span v-if="dirty" class="mr-1 inline-flex items-center gap-1.5 text-sm font-semibold text-bc-warning-ink" role="status" data-testid="unsaved">
            <span class="size-2 rounded-full bg-bc-warning-dot" aria-hidden="true"></span>{{ __('Unsaved changes') }}
          </span>
          <button v-if="!isNew" type="button" class="btn btn-outline max-lg:min-h-11" data-testid="preview" @click="preview">
            <span class="lucide-external-link size-4" aria-hidden="true"></span>{{ __('Preview') }}
          </button>
          <UiButton variant="primary" :label="isNew ? __('Create') : __('Save')" :loading="saving" class="max-lg:min-h-11" data-testid="save" @click="save" />
        </template>
      </PageHeader>
    </div>

    <p v-if="notice" class="mb-3 rounded-md border border-bc-info-line bg-bc-info-bg px-4 py-2.5 text-sm text-bc-info-ink" role="status" data-testid="template-notice">{{ notice }}</p>
    <p v-if="showTeamHint" class="mb-3 text-sm text-ink-muted" role="status">{{ __('Add the hosts on the Team tab before you share this link.') }}</p>

    <div class="grid grid-cols-[minmax(0,1fr)] gap-4 lg:grid-cols-12">
      <div class="panel min-w-0 lg:col-span-8">
        <div class="px-5 pt-2">
          <UiTabs :model-value="tab" :tabs="tabs" :ariaLabel="__('Event type sections')" keep-alive @update:model-value="setTab">
            <template #tab-details>
              <div class="max-w-[720px] py-5"><DetailsTab :form="form" :errors="errors" :teams="teams" :is-new="isNew" /></div>
            </template>
            <template #tab-limits>
              <div class="max-w-[720px] py-5"><LimitsTab :form="form" :errors="errors" :schedules="schedules" /></div>
            </template>
            <template #tab-location>
              <div class="max-w-[720px] py-5"><LocationTab :form="form" :errors="errors" :options="locationOptions" :options-error="locationError" /></div>
            </template>
            <template #tab-questions>
              <div class="max-w-[720px] py-5"><QuestionEditor :form="form" :errors="errors" /></div>
            </template>
            <template #tab-team>
              <div class="max-w-[720px] py-5"><TeamTab :form="form" :errors="errors" :pickable="pickable" :rule-text="ruleText" /></div>
            </template>
            <template #tab-share>
              <div class="max-w-[720px] py-5"><ShareTab v-if="!isNew" :form="form" /></div>
            </template>
          </UiTabs>
        </div>
      </div>

      <aside class="hidden lg:col-span-4 lg:block" :aria-label="__('How invitees see it')">
        <div class="panel sticky top-40 overflow-hidden" data-testid="preview-card">
          <div class="h-1.5 w-full" :style="{ backgroundColor: form.color }" aria-hidden="true"></div>
          <div class="grid gap-1 p-5">
            <p class="text-xs font-semibold text-ink-faint">{{ __('How invitees see it') }}</p>
            <h2 class="text-lg font-bold text-ink">{{ form.title || __('Untitled') }}</h2>
            <p class="text-sm text-ink-muted">{{ __('{0} min', [Number.isFinite(form.duration_minutes) ? form.duration_minutes : '…']) }} · {{ kindLabel(form.kind) }}</p>
            <p class="text-sm text-ink-muted">{{ locationLabel }}</p>
            <p v-if="form.description" class="mt-2 line-clamp-4 whitespace-pre-line text-sm text-ink">{{ form.description }}</p>
          </div>
          <div class="grid gap-3 border-t border-line p-5" aria-hidden="true" data-testid="preview-slots">
            <p class="text-xs font-semibold text-ink-faint">{{ __('Invitees pick a time like this') }}</p>
            <div class="grid grid-cols-3 gap-2">
              <span v-for="t in previewTimes" :key="t" class="rounded-md border px-2 py-1.5 text-center text-sm font-semibold tabular-nums" :style="{ borderColor: form.color, color: form.color }">{{ t }}</span>
            </div>
            <span class="rounded-md px-3 py-2 text-center text-sm font-bold text-white" :style="{ backgroundColor: form.color }">{{ __('Confirm booking') }}</span>
            <p v-if="form.questions && form.questions.length" class="text-xs text-ink-muted">{{ plural(form.questions.length, '{0} question before booking', '{0} questions before booking') }}</p>
          </div>
        </div>
      </aside>
    </div>
  </template>

  <UiDialog :open="leaveOpen" :title="__('Leave without saving?')" size="sm" icon="lucide-triangle-alert" tone="warning" :dismissible="false" :show-close="false" @update:open="(v) => !v && answerLeave(false)">
    <p class="text-sm text-ink-muted">{{ __('Your changes will be lost.') }}</p>
    <template #actions>
      <button type="button" class="btn btn-outline" data-testid="leave-confirm" @click="answerLeave(true)">{{ __('Leave') }}</button>
      <button type="button" class="btn btn-primary" data-testid="leave-keep" @click="answerLeave(false)">{{ __('Keep editing') }}</button>
    </template>
  </UiDialog>
</template>
