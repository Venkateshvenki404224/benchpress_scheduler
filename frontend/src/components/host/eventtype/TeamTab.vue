<script setup lang="ts">
// Team tab (team-owned types only; 44-ux-spec.md section 6.2, assignment rules 44-ux.md §5). Round robin: "How the
// host is picked" (UiRadioGroup, Round robin / Load balancing, saved as `assignment_method`), a note on what the list
// order means, the hosts as a UiOrderedList (the order is the turn order; Move up, Move down, Remove, a polite status)
// with each host's Role, the rule text for the picked method (the server's `rule_texts`, these same words as the
// fallback) and the assignment rules line (an admin gets a link to Settings > Assignment rules; a host or team
// manager reads who sets them up, no admin named). Priority and weight are gone (owner decision D-2). Collective:
// the list without order or roles (everyone attends). "Add host" is a UiCombobox of active hosts (names only, no
// emails); "Add at least one host" shows under it.
import { __ } from '@/i18n'
import { computed, nextTick, ref } from 'vue'
import { UiCombobox, UiLink, UiOrderedList, UiRadioGroup, UiSelect } from '@/components/ui'
import { settingsTo } from '@/lib/settingsLink'
import { isAdmin } from '@/stores/session'
import type { EventHostRow, EventTypeForm, FieldErrors } from './model'

export interface PickerHost {
  name: string
  display_name: string
  photo?: string
}
const props = withDefaults(
  defineProps<{
    form: EventTypeForm
    errors: FieldErrors
    pickable: PickerHost[]
    /** host.get_team_counts `rule_text` (the general words); used when the method has no text of its own. */
    ruleText?: string
    /** host.get_team_counts `rule_texts`, by stored method value. */
    ruleTexts?: Record<string, string>
  }>(),
  { ruleText: '', ruleTexts: () => ({}) },
)

// 44-ux.md §3, word for word: the fallback when the server's words have not arrived.
const FALLBACK_RULES: Record<string, string> = {
  'Round Robin': __(
    'Who gets the meeting: the rotating hosts take turns in the order of this list. A host who is busy at the time the invitee picks is skipped, and the turn goes to the next free host. Hosts marked Always included join every meeting.',
  ),
  'Load Balancing': __(
    'Who gets the meeting: of the rotating hosts free at the time the invitee picks, the one with the fewest upcoming meetings, counting all their event types. If two have the same number, the one higher in this list gets it. Hosts marked Always included join every meeting.',
  ),
}
const method = computed(() => props.form.assignment_method)
const rule = computed(() => props.ruleTexts[method.value] || FALLBACK_RULES[method.value] || props.ruleText)
const showRotation = computed(() => props.form.kind === 'Round robin')
const METHODS = [
  { value: 'Round Robin', label: __('Round robin'), help: __('The rotating hosts take turns in the order of the list below.'), testid: 'method-round-robin' },
  { value: 'Load Balancing', label: __('Load balancing'), help: __('The free host with the fewest upcoming meetings gets it. The list order breaks ties.'), testid: 'method-load-balancing' },
]
const orderNote = computed(() =>
  method.value === 'Load Balancing'
    ? __('Ties go to the rotating host higher in this list. Hosts marked Always included join every meeting.')
    : __('Rotating hosts take turns from the top of this list. Hosts marked Always included join every meeting.'),
)
const ROLE = [
  { value: 'Fixed', label: __('Always included') },
  { value: 'Rotating', label: __('Rotates') },
]
const admin = computed(() => isAdmin())

const choices = computed(() =>
  props.pickable.filter((h) => !props.form.hosts.some((x) => x.host === h.name)).map((h) => ({ value: h.name, label: h.display_name })),
)
const picked = ref<string | number | null>(null)
function add(v: string | number | null) {
  const h = props.pickable.find((x) => x.name === v)
  if (!h) return
  props.form.hosts.push({ host: h.name, display_name: h.display_name, role: props.form.kind === 'Collective' ? 'Fixed' : 'Rotating' })
  picked.value = null
}
function setHosts(rows: EventHostRow[]) {
  props.form.hosts.splice(0, props.form.hosts.length, ...rows)
}
const addBox = ref<HTMLElement | null>(null)
/** The last host was removed: focus goes to "Add host" (44-ux.md §2.4). */
function focusAdd() {
  nextTick(() => addBox.value?.querySelector<HTMLElement>('input')?.focus())
}
</script>

<template>
  <div class="flex flex-col gap-6" data-testid="tab-team">
    <p v-if="form.kind === 'One-on-one' || form.kind === 'Group'" class="text-sm text-ink-2">
      {{ __('Hosts only matter for round robin and collective types. Change the kind on the Details tab to use them.') }}
    </p>

    <UiRadioGroup
      v-if="showRotation"
      v-model="form.assignment_method"
      :options="METHODS"
      :label="__('How the host is picked')"
      name="assignment_method"
      :error="errors.assignment_method"
      data-testid="f-assignment-method"
    />

    <section class="flex flex-col gap-3" aria-labelledby="et-hosts">
      <h3 id="et-hosts" class="text-md font-semibold text-ink">{{ __('Hosts') }}</h3>
      <p v-if="showRotation" class="text-sm text-ink-2" data-testid="hosts-order-note">{{ orderNote }}</p>
      <UiOrderedList
        :model-value="form.hosts"
        item-key="host"
        item-label="display_name"
        :label="__('Hosts')"
        testid="host"
        :movable="showRotation"
        :numbered="showRotation"
        class="border-y border-line"
        @update:model-value="setHosts"
        @empty="focusAdd"
      >
        <!-- Round robin: the Role select sits beside the name, and under it below 640 px so the name is never cut. -->
        <template v-if="showRotation" #item="{ item, index }">
          <div class="flex min-w-0 flex-col gap-1.5 py-1.5 sm:flex-row sm:items-center sm:gap-3">
            <span class="min-w-0 flex-1 truncate text-sm font-medium text-ink">{{ item.display_name }}</span>
            <UiSelect
              :model-value="item.role"
              :options="ROLE"
              size="sm"
              class="w-full max-w-40 sm:w-40"
              :aria-label="__('Role of {0}', [item.display_name])"
              :data-testid="'host-role-' + index"
              @update:model-value="(v: string | number | null) => (item.role = v === 'Fixed' ? 'Fixed' : 'Rotating')"
            />
          </div>
        </template>
        <template #empty>
          <p class="text-sm text-ink-2" data-testid="hosts-empty">{{ __('No hosts yet.') }}</p>
        </template>
      </UiOrderedList>

      <div ref="addBox">
        <UiCombobox
          v-model="picked"
          :options="choices"
          :label="__('Add host')"
          :placeholder="__('Search by name')"
          :empty-text="__('No more hosts to add.')"
          :error="errors.hosts"
          data-testid="host-add"
          @update:model-value="add"
        />
      </div>
    </section>

    <div v-if="showRotation" class="flex flex-col gap-2">
      <p class="text-sm text-ink-2" data-testid="rule-text">{{ rule }}</p>
      <p class="text-sm text-ink-2" data-testid="rules-note">
        {{ __("Assignment rules can send bookings to other hosts by the invitee's answer or the day.") }}
        <template v-if="admin">
          <UiLink :to="settingsTo('assignment-rules')" data-testid="rules-link">{{ __('Assignment rules') }}</UiLink>
        </template>
        <template v-else>{{ __('A Scheduler admin in your workspace sets them up.') }}</template>
      </p>
    </div>
  </div>
</template>
