<script setup lang="ts">
// Details tab: owner (new only), title, link name, description, kind, duration, colour, confirmation, secret link,
// on/off, reminders (at the end, plan 4.1). Edits `form` in place; `errors` are shown beside their field.
import { __, plural } from '@/i18n'
import { computed, ref, watch } from 'vue'
import { UiInput, UiRadioGroup, UiSelect, UiSwitch } from '@/components/ui'
import { session } from '@/stores/session'
import ColorSwatches from './ColorSwatches.vue'
import { KINDS, TEAM_KINDS, ownableTeams, slugify, type EventTypeForm, type FieldErrors, type Kind } from './model'

export interface TeamLite {
  name: string
  title: string
  slug: string
  /** From host.list_teams: the user may create and change this team's event types (a team manager or an admin). */
  can_manage?: boolean
}
const props = defineProps<{ form: EventTypeForm; errors: FieldErrors; teams: TeamLite[]; isNew: boolean }>()

const slugTouched = ref(!props.isNew)
watch(
  () => props.form.title,
  (t) => {
    if (props.isNew && !slugTouched.value) props.form.slug = slugify(t)
  },
)
function onSlug(v: string) {
  slugTouched.value = true
  // From now on the host's link address is sent; until then the server picks a free one from the title (30 G9).
  props.form.slug_auto = false
  props.form.slug = v.toLowerCase().replace(/[^a-z0-9-]/g, '-').slice(0, 50)
}

const team = computed(() => props.teams.find((t) => t.name === props.form.team))
const prefix = computed(() => {
  if (props.form.route_key) return '/book/' + props.form.route_key.replace(/[^/]*$/, '')
  return props.form.owner_kind === 'Team' ? `/book/t/${team.value?.slug || '…'}/` : `/book/h/${session.host?.slug || '…'}/`
})

const ownTeams = computed(() => ownableTeams(props.teams))
const ownerOptions = computed(() => [
  { value: 'me', label: __('Me') },
  ...ownTeams.value.map((t) => ({ value: 'team:' + t.name, label: __('Team: {0}', [t.title]) })),
])
const owner = computed(() => (props.form.owner_kind === 'Team' ? 'team:' + props.form.team : 'me'))
function setOwner(v: string | number | null) {
  const s = String(v)
  if (s === 'me') {
    props.form.owner_kind = 'Host'
    props.form.team = ''
    if (TEAM_KINDS.includes(props.form.kind)) props.form.kind = 'One-on-one'
  } else {
    props.form.owner_kind = 'Team'
    props.form.team = s.slice(5)
    if (!TEAM_KINDS.includes(props.form.kind)) props.form.kind = 'Round robin'
  }
}

const kindHelp: Record<Kind, string> = {
  'One-on-one': __('One host, one invitee'),
  'Round robin': __('Rotates between team members'),
  Collective: __('All team members attend'),
  Group: __('Several invitees share one time'),
}
const kindLabels: Record<Kind, string> = { 'One-on-one': __('One-on-one'), 'Round robin': __('Round robin'), Collective: __('Collective'), Group: __('Group') }
const kindOptions = computed(() =>
  KINDS.map((k) => {
    const teamOwned = props.form.owner_kind === 'Team'
    const blocked = (TEAM_KINDS.includes(k) && !teamOwned) || (!TEAM_KINDS.includes(k) && teamOwned)
    return {
      value: k,
      label: kindLabels[k],
      help: blocked ? (teamOwned ? __('For one host only') : __('Needs a team')) : kindHelp[k],
      disabled: blocked,
      disabledReason: blocked && teamOwned
        ? __('Team links use Round robin or Collective. Choose Me as the owner for this.')
        : blocked
          ? ownTeams.value.length
            ? __('Choose a team as the owner to use this.')
            : props.teams.length
              ? __('Only a team manager or an admin can make team event types.')
              : __('You are not in a team yet.')
          : undefined,
    }
  }),
)

// Duration: presets plus "Custom" with a number field.
const PRESETS = [15, 30, 45, 60, 90, 120]
const customDuration = ref(!PRESETS.includes(props.form.duration_minutes))
const durationOptions = computed(() => [...PRESETS.map((m) => ({ value: m, label: __('{0} min', [m]) })), { value: 'custom', label: __('Custom') }])
const durationValue = computed(() => (customDuration.value ? 'custom' : props.form.duration_minutes))
function setDuration(v: string | number | null) {
  if (v === 'custom') {
    customDuration.value = true
  } else {
    customDuration.value = false
    props.form.duration_minutes = Number(v)
  }
}
function setCustomDuration(v: string) {
  props.form.duration_minutes = v === '' ? NaN : Number(v)
}

// Reminders
const BEFORE = [
  { value: 1440, label: __('1 day before') },
  { value: 120, label: __('2 hours before') },
  { value: 60, label: __('1 hour before') },
  { value: 30, label: __('30 minutes before') },
]
const beforeOptions = (current: number) => (BEFORE.some((b) => b.value === current) ? BEFORE : [...BEFORE, { value: current, label: plural(current, '{0} minute before', '{0} minutes before') }])
const WHO = [
  { value: 'Invitee', label: __('Invitee') },
  { value: 'Host', label: __('Host') },
  { value: 'Both', label: __('Invitee and host') },
]
// The server allows at most 5 reminders (MAX_REMINDERS in scheduler_event_type.py): the button stops there.
const MAX_REMINDERS = 5
const reminderFull = computed(() => props.form.reminders.length >= MAX_REMINDERS)
function addReminder() {
  if (reminderFull.value) return
  const used = props.form.reminders.map((r) => r.minutes_before)
  const next = BEFORE.find((b) => !used.includes(b.value))?.value ?? 60
  props.form.reminders.push({ minutes_before: next, recipient: 'Invitee' })
}
</script>

<template>
  <div class="grid gap-5" data-testid="tab-details">
    <UiSelect
      v-if="isNew"
      :model-value="owner"
      :options="ownerOptions"
      :label="__('Who is this for?')"
      :help="ownTeams.length ? __('Pick a team to use round robin or collective.') : undefined"
      :error="errors.team"
      data-testid="f-owner"
      @update:model-value="setOwner"
    />
    <UiInput v-model="form.title" :label="__('Title')" maxlength="140" :error="errors.title" data-testid="f-title" autocomplete="off" />
    <div>
      <UiInput
        :model-value="form.slug"
        :label="__('Link name')"
        :error="errors.slug"
        :help="errors.slug ? undefined : __('Letters, numbers and dashes.')"
        data-testid="f-slug"
        autocomplete="off"
        spellcheck="false"
        @update:model-value="onSlug"
      />
      <p class="mt-1 truncate text-xs text-ink-faint" data-testid="slug-prefix">{{ prefix }}{{ form.slug }}</p>
    </div>
    <div :class="errors.description ? 'has-error' : ''">
      <label for="et-description" class="form-label">{{ __('Description') }} <span class="font-normal text-ink-faint">({{ __('Optional') }})</span></label>
      <textarea id="et-description" v-model="form.description" class="form-input w-full" rows="3" maxlength="4000" data-testid="f-description" :aria-invalid="errors.description ? 'true' : undefined"></textarea>
      <p v-if="errors.description" class="form-error">{{ errors.description }}</p>
    </div>

    <UiRadioGroup v-model="form.kind" :options="kindOptions" variant="cards" orientation="horizontal" :label="__('Kind')" :error="errors.kind" data-testid="f-kind" />

    <div class="grid gap-3 sm:grid-cols-2">
      <UiSelect :model-value="durationValue" :options="durationOptions" :label="__('Duration')" :error="customDuration ? undefined : errors.duration_minutes" data-testid="f-duration" @update:model-value="setDuration" />
      <UiInput
        v-if="customDuration"
        :model-value="Number.isFinite(form.duration_minutes) ? form.duration_minutes : ''"
        type="number"
        inputmode="numeric"
        min="5"
        max="720"
        :label="__('Minutes')"
        :error="errors.duration_minutes"
        data-testid="f-duration-custom"
        @update:model-value="setCustomDuration"
      />
    </div>

    <ColorSwatches v-model="form.color" :error="errors.color" />

    <UiSwitch v-model="form.requires_confirmation" :label="__('Needs my confirmation')" :help="__('Invitees see \'Waiting for confirmation\' until you accept.')" data-testid="f-confirm" />
    <UiSwitch v-model="form.is_secret" :label="__('Hide from my booking page')" :help="__('Only people who have the link can book. It is not listed.')" data-testid="f-secret" />
    <UiSwitch v-model="form.is_active" :label="__('Active')" :help="__('When off, the link shows \'Page not found\'.')" data-testid="f-active" />

    <section aria-labelledby="et-reminders" class="grid gap-2 border-t border-line pt-5" data-testid="reminders">
      <h3 id="et-reminders" class="text-sm font-bold text-ink">{{ __('Reminders') }}</h3>
      <p v-if="!form.reminders.length" class="text-sm text-ink-muted">{{ __('No reminders. Confirmation emails are always sent.') }}</p>
      <div v-for="(r, i) in form.reminders" :key="i" class="grid items-end gap-2 sm:grid-cols-[1fr_1fr_auto]" :data-testid="'reminder-' + i">
        <UiSelect v-model="r.minutes_before" :options="beforeOptions(r.minutes_before)" :label="__('Email reminder')" />
        <UiSelect v-model="r.recipient" :options="WHO" :label="__('Send to')" />
        <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Remove reminder')" @click="form.reminders.splice(i, 1)">
          <span class="lucide-x size-4" aria-hidden="true"></span>
        </button>
      </div>
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
        <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="reminderFull" :aria-describedby="reminderFull ? 'et-reminders-max' : undefined" data-testid="add-reminder" @click="addReminder"><span class="lucide-plus size-4" aria-hidden="true"></span>{{ __('Add reminder') }}</button>
        <p v-if="reminderFull" id="et-reminders-max" class="form-help !mt-0" data-testid="reminders-max">{{ __('Up to 5 reminders.') }}</p>
      </div>
    </section>
  </div>
</template>
