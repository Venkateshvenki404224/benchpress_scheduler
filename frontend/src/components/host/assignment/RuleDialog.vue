<script setup lang="ts">
// The New / Edit assignment rule dialog (A-05; docs/assignment-rules/44-ux.md §2). A UiDialog (size lg) over the
// Settings dialog with a UiForm in three groups: the rule name; "When this rule fits" (event types, the invitee's
// answer, days); "Who gets the meeting" (method, the ordered hosts); priority beside the name. Two columns from
// 1024 px in a wide dialog, Save pinned at the bottom (owner, 12 Dec 2026: no scrolling to see the options).
// The options (round robin event types with their shared booking questions and rotating hosts) come from
// admin.get_assignment_rule_options when the dialog opens; the page's copy shows at once while they refresh.
// Checks run on Save with the server's words (model.ts validate); a problem that a change of event types creates (a
// question not on every type, a host who no longer rotates, a type that is no longer round robin) shows at once and
// nothing is dropped silently. Server refusals (417 data.fields {key: message}, keys incl. hosts.<i>) land by their
// field. One to three errors: focus goes to the first; more: the summary (rf-error-summary) takes focus. Typed values
// always stay. Closing with a change asks first (UiAlertDialog rf-discard-dialog).
// Keyboard: Tab follows the field order, then Cancel, the primary button, then Close; Enter in Rule name or Priority
//   submits; Escape closes (asking first when changed). The host list is UiOrderedList (Move up, Move down, Remove).
// Kit parts only (components/ui): UiDialog, UiForm, UiInput, UiCheckbox, UiSelect, UiTextarea, UiToggleGroup,
// UiRadioGroup, UiOrderedList, UiCombobox, UiNumberField, UiButton, UiLink, UiAlertDialog, UiDataState.
import { computed, nextTick, ref, watch } from 'vue'
import { __ } from '@/i18n'
import {
  UiAlertDialog,
  UiButton,
  UiCheckbox,
  UiCombobox,
  UiDataState,
  UiDialog,
  UiForm,
  UiInput,
  UiLink,
  UiNumberField,
  UiOrderedList,
  UiRadioGroup,
  UiSelect,
  UiTextarea,
  UiToggleGroup,
  failureState,
  type UiDataStatus,
} from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { connection } from '@/stores/ui'
import {
  PRIORITY_MAX,
  PRIORITY_MIN,
  checkedTypes,
  errorKeysInOrder,
  formFromRule,
  hostChoices,
  isChoice,
  liveErrors,
  payload,
  pickedQuestion,
  sharedQuestions,
  snapshot,
  staleTypes,
  validate,
  type OptionEventType,
  type RuleForm,
  type RuleHost,
  type RuleOptions,
  type RuleRow,
} from './model'
import { WEEKDAYS, weekdayName } from './summary'

const props = defineProps<{ open: boolean; rule: RuleRow | null; options: RuleOptions | null }>()
const emit = defineEmits<{ 'update:open': [boolean]; saved: [RuleRow]; options: [RuleOptions] }>()

const opts = ref<RuleOptions | null>(props.options)
const optsError = ref<unknown>(null)
const form = ref<RuleForm>(formFromRule(null))
const initial = ref(snapshot(form.value))
const submitted = ref<Record<string, string>>({})
const attempted = ref(false)
const notSaved = ref('')
const saving = ref(false)
const discardOpen = ref(false)
let discarding = false

watch(
  () => props.options,
  (o) => {
    if (o) opts.value = o
  },
)

let seq = 0
async function loadOptions() {
  const my = ++seq
  optsError.value = null
  try {
    const r = await api.get<RuleOptions>('admin.get_assignment_rule_options', {})
    if (my !== seq) return
    opts.value = { ...r, event_types: Array.isArray(r?.event_types) ? r.event_types : [] }
    emit('options', opts.value)
    focusTitleIfOutside()
  } catch (e) {
    if (my === seq) optsError.value = e
  }
}

watch(
  () => props.open,
  (o) => {
    if (!o) return
    form.value = formFromRule(props.rule)
    initial.value = snapshot(form.value)
    submitted.value = {}
    attempted.value = false
    notSaved.value = ''
    discardOpen.value = false
    discarding = false
    if (props.options) opts.value = props.options
    loadOptions()
  },
  { immediate: true },
)

const optState = computed<UiDataStatus>(() => (opts.value ? 'ready' : optsError.value ? failureState(optsError.value) : 'loading'))
const dirty = computed(() => snapshot(form.value) !== initial.value)
const isNew = computed(() => !props.rule)

// -- errors: the live problems, then what Save or the server said (cleared field by field as the admin edits) --
const errors = computed<Record<string, string>>(() => ({ ...liveErrors(opts.value, form.value, props.rule), ...submitted.value }))
const errorKeys = computed(() => errorKeysInOrder(errors.value))
const showSummary = computed(() => attempted.value && errorKeys.value.length > 3)

function drop(match: (k: string) => boolean) {
  const keys = Object.keys(submitted.value)
  if (!keys.some(match)) return
  submitted.value = Object.fromEntries(Object.entries(submitted.value).filter(([k]) => !match(k)))
}
const isHostKey = (k: string) => k === 'hosts' || k.startsWith('hosts.')
watch(() => form.value.title, () => drop((k) => k === 'title'))
watch(
  () => form.value.event_types.join('\n'),
  () => drop((k) => k === 'event_types' || k === 'question_key' || k.startsWith('hosts.')),
)
watch(() => form.value.question_key, () => drop((k) => k === 'question_key' || k === 'answer_values'))
watch(() => form.value.answer_values.join('\n') + '\u0000' + form.value.answers_text, () => drop((k) => k === 'answer_values'))
watch(() => form.value.days.join(','), () => drop((k) => k === 'days'))
watch(() => form.value.rule, () => drop((k) => k === 'rule'))
watch(() => form.value.hosts.map((h) => h.host).join(','), () => drop(isHostKey))
watch(() => form.value.priority, () => drop((k) => k === 'priority'))

const LABELS: Record<string, string> = {
  title: 'Rule name',
  event_types: 'Event types',
  question_key: "Invitee's answer",
  answer_values: 'Fits when the answer is',
  days: 'Days',
  rule: 'How the host is picked',
  hosts: 'Hosts',
  priority: 'Priority',
}
const baseKey = (k: string) => (k.startsWith('hosts.') ? 'hosts' : k)
const labelOf = (k: string) => __(LABELS[baseKey(k)] || 'Rule name')
const fieldId = (k: string) => 'rf-field-' + baseKey(k)

const FOCUS: Record<string, string> = {
  title: '[data-testid="rf-title"]',
  event_types: '[data-testid="rf-event-types"] [role="checkbox"]',
  question_key: '[data-testid="rf-question"]',
  answer_values: '[data-testid="rf-answers"] [role="checkbox"], [data-testid="rf-answers-text"]',
  days: '[data-testid="rf-days"] button',
  rule: '[data-testid="rf-method"] [role="radio"]',
  hosts: '[data-testid="rf-host-add"]',
  priority: '[data-testid="rf-priority"]',
}
function dialogEl(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-testid="rule-dialog"]')
}
function focusKey(k: string) {
  const sel = k.startsWith('hosts.') ? `[data-testid="rf-host-remove-${k.slice(6)}"]` : FOCUS[k] || FOCUS.title
  dialogEl()?.querySelector<HTMLElement>(sel)?.focus()
}
const summaryEl = ref<HTMLElement | null>(null)
async function focusAfterFailure() {
  await nextTick()
  if (showSummary.value) summaryEl.value?.focus()
  else if (errorKeys.value.length) focusKey(errorKeys.value[0])
}

function focusTitle(): boolean {
  const el = dialogEl()?.querySelector<HTMLElement>('[data-testid="rf-title"]')
  el?.focus()
  return !!el
}
function onOpenFocus(e: Event) {
  if (dialogEl()?.querySelector('[data-testid="rf-title"]')) {
    e.preventDefault()
    focusTitle()
  }
}
function focusTitleIfOutside() {
  nextTick(() => {
    const d = dialogEl()
    if (props.open && d && !d.querySelector('form')?.contains(document.activeElement)) focusTitle()
  })
}

// -- event types --
interface TypeRow {
  name: string
  title: string
  help?: string
}
function typeHelp(e: OptionEventType): string | undefined {
  const off = !(e.is_active === undefined || e.is_active === null || Number(e.is_active) === 1 || e.is_active === true)
  if (e.team_title) return off ? __('{0}, off', [e.team_title]) : e.team_title
  return off ? __('Off') : undefined
}
const typeRows = computed<TypeRow[]>(() => {
  const rows: TypeRow[] = (opts.value?.event_types || []).map((e) => ({ name: e.name, title: e.title, help: typeHelp(e) }))
  for (const n of staleTypes(opts.value, form.value)) rows.push({ name: n, title: props.rule?.event_types.find((e) => e.name === n)?.title || n })
  return rows
})
function toggleType(name: string, on: boolean | 'indeterminate') {
  const set = new Set(form.value.event_types)
  if (on === true) set.add(name)
  else set.delete(name)
  // Kept in the order they are listed, so the first checked type is the one questions and hosts read first.
  form.value.event_types = typeRows.value.map((r) => r.name).filter((n) => set.has(n))
}
const checked = computed(() => checkedTypes(opts.value, form.value))

// -- the invitee's answer --
const shared = computed(() => sharedQuestions(opts.value, form.value))
const question = computed(() => pickedQuestion(opts.value, form.value, props.rule))
const questionOptions = computed(() => {
  const list = shared.value.map((q) => ({ label: q.label, value: q.key }))
  const q = question.value
  if (q && !list.some((o) => o.value === q.key)) list.push({ label: q.label, value: q.key })
  return [{ label: __('Any answer'), value: '' }, ...list]
})
const questionDisabled = computed(() => !form.value.question_key && (!checked.value.length || !shared.value.length))
const questionHelp = computed(() => {
  if (!checked.value.length) return __('Choose an event type first.')
  if (!shared.value.length) {
    return __('These event types have no booking question in common. Choose fewer event types, or add the same question to each.')
  }
  return __('Optional. Pick a booking question to match on.')
})
function onQuestion(v: string | number | null) {
  const key = v === null || v === undefined ? '' : String(v)
  if (key === form.value.question_key) return
  // Another question: the old answers belong to the old question.
  form.value.question_key = key
  form.value.answer_values = []
  form.value.answers_text = ''
}
const answerChoices = computed(() => {
  const q = question.value
  if (!q || !isChoice(q)) return []
  const list = q.options.map((o) => ({ value: o, label: o }))
  const known = new Set(q.options.map((o) => o.toLowerCase()))
  for (const v of form.value.answer_values) {
    if (!known.has(v.toLowerCase())) list.push({ value: v, label: __('{0} (no longer a choice)', [v]) })
  }
  return list
})
const isAnswer = (v: string) => form.value.answer_values.some((x) => x.toLowerCase() === v.toLowerCase())
function toggleAnswer(v: string, on: boolean | 'indeterminate') {
  form.value.answer_values = answerChoices.value
    .filter((c) => (c.value.toLowerCase() === v.toLowerCase() ? on === true : isAnswer(c.value)))
    .map((c) => c.value)
}

// -- days --
const DAY_IDS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
// The button shows the short name and is named by the long one (hidden text, not aria-label, so the visible words stay
// part of the name: WCAG 2.5.3).
const dayOptions = WEEKDAYS.map((d, i) => ({ value: d, label: weekdayName(i, 'short'), testid: 'rf-day-' + DAY_IDS[i] }))
const longDay = (d: string) => weekdayName(WEEKDAYS.indexOf(d as (typeof WEEKDAYS)[number]), 'long')
const daysHelp = computed(() =>
  opts.value?.time_zone
    ? __('The day of the meeting, in the workspace time zone ({0}). None picked means every day.', [opts.value.time_zone])
    : __('The day of the meeting, in the workspace time zone. None picked means every day.'),
)
function onDays(v: string | string[]) {
  const set = new Set(Array.isArray(v) ? v : [v])
  form.value.days = WEEKDAYS.filter((d) => set.has(d))
}

// -- who gets the meeting --
const methodOptions = computed(() => [
  {
    value: 'Round Robin',
    label: __('Round robin'),
    help: __('Hosts take turns in the order below. A host who is busy at that time is skipped.'),
    testid: 'rf-method-round-robin',
  },
  {
    value: 'Load Balancing',
    label: __('Load balancing'),
    help: __('The free host with the fewest upcoming meetings gets it. The order below breaks ties.'),
    testid: 'rf-method-load-balancing',
  },
])
const hostsNote = computed(() => (form.value.rule === 'Load Balancing' ? __('Ties go to the host higher in the list.') : __('Turn order, from the top.')))
const addOptions = computed(() => {
  const inList = new Set(form.value.hosts.map((h) => h.host))
  return hostChoices(opts.value, form.value)
    .filter((h) => !inList.has(h.host))
    .map((h) => ({ label: h.display_name || h.host, value: h.host }))
})
function addHost(v: string | number | null) {
  if (v === null || v === undefined || v === '') return
  const h = hostChoices(opts.value, form.value).find((x) => x.host === String(v))
  if (!h || form.value.hosts.some((x) => x.host === h.host)) return
  form.value.hosts = [...form.value.hosts, { host: h.host, display_name: h.display_name || h.host } as RuleHost]
  // Focus stays in the field so the next host can be added at once (a pointer pick removes the option it clicked).
  focusAdd()
}
function focusAdd() {
  nextTick(() => {
    const el = () => dialogEl()?.querySelector<HTMLElement>('[data-testid="rf-host-add"]')
    el()?.focus()
    window.requestAnimationFrame(() => {
      if (document.activeElement === document.body) el()?.focus()
    })
  })
}
const lastHostLine = computed(() =>
  props.rule && form.value.rule === 'Round Robin' && props.rule.last_host_name
    ? __('Last assigned: {0}. The next booking starts after them.', [props.rule.last_host_name])
    : '',
)

// -- save and close --
async function save() {
  if (saving.value) return
  notSaved.value = ''
  const errs = validate(opts.value, form.value, props.rule)
  submitted.value = errs
  if (Object.keys(errs).length) {
    attempted.value = true
    focusAfterFailure()
    return
  }
  if (connection.offline) return
  saving.value = true
  try {
    const row = await api.post<RuleRow>('admin.save_assignment_rule', { rule: payload(opts.value, form.value, props.rule) })
    initial.value = snapshot(form.value)
    emit('saved', row)
  } catch (e) {
    const err = e as { data?: { fields?: unknown }; messages?: string[] } | null
    const fields = err?.data?.fields
    const mapped: Record<string, string> = {}
    const fallback = __('Check this answer and try again.')
    if (Array.isArray(fields)) {
      for (const k of fields) if (k) mapped[String(k)] = (Array.isArray(err?.messages) && err!.messages[0]) || fallback
    } else if (fields && typeof fields === 'object') {
      for (const [k, v] of Object.entries(fields as Record<string, unknown>)) mapped[k] = Array.isArray(v) ? v.join(' ') : v ? String(v) : fallback
    }
    if (Object.keys(mapped).length) {
      submitted.value = mapped
      attempted.value = true
      focusAfterFailure()
    } else {
      notSaved.value = __('Not saved. {0}', [errorMessage(e)])
    }
  } finally {
    saving.value = false
  }
}

// Enter in Priority saves, as in Rule name. The number field takes Enter to commit what was typed, so the save waits
// for that commit.
function submitFromPriority(e: KeyboardEvent) {
  if (e.isComposing) return
  e.preventDefault()
  nextTick(save)
}

function requestClose() {
  if (saving.value) return
  if (dirty.value) discardOpen.value = true
  else emit('update:open', false)
}
function onOpenChange(v: boolean) {
  if (!v) requestClose()
}
function discard() {
  discarding = true
  discardOpen.value = false
  emit('update:open', false)
}
function onDiscardCloseFocus(e: Event) {
  // Discarding closes the rule dialog too; its own close returns focus to what opened it.
  if (discarding) e.preventDefault()
}

const H3 = 'text-md font-semibold text-ink'
</script>

<template>
  <UiDialog
    :open="open"
    size="wide"
    :title="isNew ? __('New assignment rule') : __('Edit {0}', [rule?.title || ''])"
    :description="__('When a booking fits this rule, one of its hosts gets the meeting.')"
    data-testid="rule-dialog"
    @update:open="onOpenChange"
    @open-auto-focus="onOpenFocus"
  >
    <UiDataState :state="optState" :label="__('The rule form')" :heading-level="3" :rows="3" @retry="loadOptions">
      <template #error>
        <div role="alert" class="max-w-[30rem] py-2" data-testid="rf-options-error">
          <h3 :class="H3">{{ __('The rule form did not load') }}</h3>
          <p class="mt-1 text-sm text-ink-2">{{ __('Check your connection, then try again.') }}</p>
          <UiButton class="mt-4" :label="__('Try again')" data-testid="rf-retry" @click="loadOptions" />
        </div>
      </template>
      <template #offline>
        <div class="max-w-[30rem] py-2" data-testid="rf-options-offline">
          <h3 :class="H3">{{ __('You are offline') }}</h3>
          <p class="mt-1 text-sm text-ink-2">{{ __('This page needs a connection to load. It loads when you are back online.') }}</p>
          <UiButton class="mt-4" :label="__('Try again')" data-testid="rf-retry" @click="loadOptions" />
        </div>
      </template>

      <UiForm :summary="false" autocomplete="off" data-testid="rf-form" @submit="save" @invalid="save">
        <div
          v-if="showSummary"
          ref="summaryEl"
          tabindex="-1"
          aria-labelledby="rf-error-summary-title"
          class="mb-6 rounded-control bg-danger-soft p-4 text-sm text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus"
          data-testid="rf-error-summary"
        >
          <div role="alert">
            <p id="rf-error-summary-title" class="font-semibold text-danger">{{ __('Not saved: {0} fields need a change', [errorKeys.length]) }}</p>
            <ul class="mt-2 flex flex-col gap-1">
              <li v-for="k in errorKeys" :key="k">
                <UiLink :href="'#' + fieldId(k)" tone="ink" standalone @click.prevent="focusKey(k)">{{ __('{0}: {1}', [labelOf(k), errors[k]]) }}</UiLink>
              </li>
            </ul>
          </div>
        </div>

        <!-- Two columns from 1024 px (owner, 12 Dec 2026: the form fits without scrolling): name and priority on top;
             where the rule applies and when on the left; who gets the meeting on the right. Save stays in view. -->
        <div class="grid gap-6">
          <div class="grid gap-x-6 gap-y-4 sm:grid-cols-[minmax(0,1fr)_11rem]">
          <UiInput
            id="rf-field-title"
            v-model="form.title"
            name="title"
            maxlength="140"
            autocomplete="off"
            :label="__('Rule name')"
            :help="__('Shown in the list and on each booking it assigns.')"
            :error="errors.title"
            data-testid="rf-title"
          />

            <UiNumberField
              id="rf-field-priority"
              v-model="form.priority"
              name="priority"
              :min="PRIORITY_MIN"
              :max="PRIORITY_MAX"
              :step="1"
              :buttons="false"
              :label="__('Priority')"
              :help="__('Highest wins when several rules fit.')"
              :error="errors.priority"
              data-testid="rf-priority"
              @keydown.enter="submitFromPriority"
            />
          </div>

          <div class="grid gap-x-10 gap-y-6 lg:grid-cols-2">
            <div class="grid content-start gap-6">
              <section class="grid gap-3" aria-labelledby="rf-group-fits">
                <h3 id="rf-group-fits" :class="H3">{{ __('Applies to') }}</h3>
            <fieldset
              id="rf-field-event_types"
              class="m-0 grid gap-1 border-0 p-0"
              :aria-describedby="errors.event_types ? 'rf-event-types-help rf-event-types-err' : 'rf-event-types-help'"
              data-testid="rf-event-types"
            >
              <legend class="mb-1 text-sm font-medium text-ink">{{ __('Event types') }}</legend>
              <UiCheckbox
                v-for="t in typeRows"
                :id="'rf-et-cb-' + t.name"
                :key="t.name"
                :model-value="form.event_types.includes(t.name)"
                :label="t.title"
                :help="t.help"
                :disabled="saving"
                :data-testid="'rf-et-' + t.name"
                @update:model-value="(v: boolean | 'indeterminate') => toggleType(t.name, v)"
              />
              <p id="rf-event-types-help" class="text-sm text-ink-2">{{ __('Round robin event types only. The rule fits a booking of any of them.') }}</p>
              <p v-if="errors.event_types" id="rf-event-types-err" class="flex items-start gap-1.5 text-sm font-medium text-danger" data-testid="rf-event-types-error">
                <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span
                ><span><span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ errors.event_types }}</span>
              </p>
            </fieldset>
              </section>
              <section class="grid gap-4" aria-labelledby="rf-group-when">
                <h3 id="rf-group-when" :class="H3">{{ __('Only when (optional)') }}</h3>
            <UiSelect
              id="rf-field-question_key"
              :model-value="form.question_key"
              :options="questionOptions"
              :label="__('Invitee\'s answer')"
              :help="questionHelp"
              :disabled="questionDisabled || saving"
              :error="errors.question_key"
              data-testid="rf-question"
              @update:model-value="onQuestion"
            />

            <template v-if="question">
              <fieldset
                v-if="isChoice(question)"
                id="rf-field-answer_values"
                class="m-0 grid gap-1 border-0 p-0"
                :aria-describedby="errors.answer_values ? 'rf-answers-help rf-answers-err' : 'rf-answers-help'"
                data-testid="rf-answers"
              >
                <legend class="mb-1 text-sm font-medium text-ink">
                  {{ question.type === 'checkboxes' ? __('Fits when the invitee ticks any of') : __('Fits when the answer is') }}
                </legend>
                <UiCheckbox
                  v-for="(c, i) in answerChoices"
                  :key="c.value"
                  :model-value="isAnswer(c.value)"
                  :label="c.label"
                  :disabled="saving"
                  :data-testid="'rf-answer-' + i"
                  @update:model-value="(v: boolean | 'indeterminate') => toggleAnswer(c.value, v)"
                />
                <p id="rf-answers-help" class="text-sm text-ink-2">{{ __('Pick one or more.') }}</p>
                <p v-if="errors.answer_values" id="rf-answers-err" class="flex items-start gap-1.5 text-sm font-medium text-danger" data-testid="rf-answers-error">
                  <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span
                  ><span><span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ errors.answer_values }}</span>
                </p>
              </fieldset>
              <UiTextarea
                v-else
                id="rf-field-answer_values"
                v-model="form.answers_text"
                name="answer_values"
                :rows="3"
                :label="__('Fits when the answer is')"
                :help="__('One answer per line. Capital letters and spaces at the ends do not matter.')"
                :error="errors.answer_values"
                data-testid="rf-answers-text"
              />
              <p class="text-sm text-ink-2" data-testid="rf-empty-answer-note">{{ __('A booking where this question is left empty does not fit this rule.') }}</p>
            </template>

            <div id="rf-field-days" class="flex min-w-0 flex-col gap-1.5">
              <span id="rf-days-label" class="text-sm font-medium text-ink">{{ __('Days') }}</span>
              <UiToggleGroup
                :model-value="form.days"
                type="multiple"
                variant="buttons"
                :options="dayOptions"
                :label="__('Days')"
                :disabled="saving"
                :aria-describedby="errors.days ? 'rf-days-help rf-days-err' : 'rf-days-help'"
                data-testid="rf-days"
                @update:model-value="onDays"
              >
                <template #item="{ option }">
                  <span aria-hidden="true">{{ option.label }}</span><span class="sr-only">{{ longDay(option.value) }}</span>
                </template>
              </UiToggleGroup>
              <p id="rf-days-help" class="text-sm text-ink-2">{{ daysHelp }}</p>
              <p v-if="errors.days" id="rf-days-err" class="flex items-start gap-1.5 text-sm font-medium text-danger" data-testid="rf-days-error">
                <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span
                ><span><span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ errors.days }}</span>
              </p>
            </div>
              </section>
            </div>

            <section class="grid content-start gap-4" aria-labelledby="rf-group-who">
              <h3 id="rf-group-who" :class="H3">{{ __('Who gets the meeting') }}</h3>
            <UiRadioGroup
              id="rf-field-rule"
              :model-value="form.rule"
              :options="methodOptions"
              :label="__('How the host is picked')"
              :disabled="saving"
              :error="errors.rule"
              data-testid="rf-method"
              @update:model-value="(v: string) => (form.rule = v === 'Load Balancing' ? 'Load Balancing' : 'Round Robin')"
            />

            <div id="rf-field-hosts-group" class="flex min-w-0 flex-col gap-2" data-testid="rf-hosts">
              <span class="text-sm font-medium text-ink">{{ __('Hosts') }}</span>
              <p class="text-sm text-ink-2" data-testid="rf-hosts-note">{{ hostsNote }}</p>
              <UiOrderedList
                v-model="form.hosts"
                item-key="host"
                item-label="display_name"
                :label="__('Hosts')"
                testid="rf-host"
                numbered
                :disabled="saving"
                @empty="focusAdd"
              >
                <template #below="{ index }">
                  <p
                    v-if="errors['hosts.' + index]"
                    class="flex items-start gap-1.5 pb-2 text-sm font-medium text-danger"
                    :data-testid="'rf-host-error-' + index"
                  >
                    <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span
                    ><span><span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ errors['hosts.' + index] }}</span>
                  </p>
                </template>
                <template #empty>
                  <p class="text-sm text-ink-2" data-testid="rf-hosts-empty">{{ __('No hosts yet.') }}</p>
                </template>
              </UiOrderedList>
              <p v-if="lastHostLine" class="text-sm text-ink-2" data-testid="rf-last-host">{{ lastHostLine }}</p>
              <UiCombobox
                id="rf-field-hosts"
                :model-value="null"
                :options="addOptions"
                :label="__('Add a host')"
                :placeholder="__('Search by name')"
                :empty-text="addOptions.length ? undefined : __('Every rotating host of these event types is in the list.')"
                :clearable="false"
                open-on-click
                :disabled="!checked.length || saving"
                :help="checked.length ? undefined : __('Choose an event type first.')"
                :error="errors.hosts"
                data-testid="rf-host-add"
                @update:model-value="addHost"
              />
            </div>
            </section>
          </div>

          <p v-if="connection.offline" class="text-sm text-ink-2" data-testid="rf-offline">
            {{ __('You are offline. Your rule is kept in this dialog; save when you are back online.') }}
          </p>

          <div class="sticky bottom-0 z-[1] -mx-5 -mb-5 flex flex-col gap-3 border-t border-line bg-paper-2 px-5 py-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-end" data-testid="rf-actions">
            <p v-if="notSaved" role="alert" class="text-sm font-medium text-danger sm:me-auto" data-testid="rf-not-saved">{{ notSaved }}</p>
            <div class="flex flex-col-reverse gap-2 sm:flex-row">
              <UiButton :label="__('Cancel')" :disabled="saving" class="max-sm:w-full" data-testid="rf-cancel" @click="requestClose" />
              <UiButton
                type="submit"
                variant="primary"
                :label="isNew ? __('Create rule') : __('Save rule')"
                :loading="saving"
                :disabled="connection.offline"
                class="max-sm:w-full"
                data-testid="rf-save"
              />
            </div>
          </div>
        </div>
      </UiForm>
    </UiDataState>

    <UiAlertDialog
      v-model:open="discardOpen"
      :title="__('Discard your changes?')"
      :description="__('Your changes to this rule are lost.')"
      :confirm-label="__('Discard changes')"
      :cancel-label="__('Keep editing')"
      confirm-testid="rf-discard-confirm"
      cancel-testid="rf-discard-keep"
      data-testid="rf-discard-dialog"
      @confirm="discard"
      @close-auto-focus="onDiscardCloseFocus"
    />
  </UiDialog>
</template>
