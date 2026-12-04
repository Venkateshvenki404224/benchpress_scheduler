<script setup lang="ts">
// Team tab (team-owned types only): hosts with role, priority and weight. Round robin shows all three; collective
// hosts all attend, so only the list is shown. The rule text is the server's (plan 2.7), with the plan's wording as the
// fallback. "Add host" is a UiCombobox of active hosts (names only, no emails).
import { __ } from '@/i18n'
import { computed, ref } from 'vue'
import { UiCombobox, UiInput, UiSelect } from '@/components/ui'
import type { EventTypeForm, FieldErrors } from './model'

export interface PickerHost {
  name: string
  display_name: string
  photo?: string
}
const props = defineProps<{ form: EventTypeForm; errors: FieldErrors; pickable: PickerHost[]; ruleText: string }>()

const FALLBACK_RULE = __(
  'Who gets the meeting: of the people free at that time we pick the highest priority, then the person with the fewest bookings for their weight in the last 30 days, then whoever was booked longest ago. A tie after that is a random pick.',
)
const rule = computed(() => props.ruleText || FALLBACK_RULE)
const showRotation = computed(() => props.form.kind === 'Round robin')
const ROLE = [
  { value: 'Fixed', label: __('Always included') },
  { value: 'Rotating', label: __('Rotates') },
]
const PRIORITY = [
  { value: 'High', label: __('High') },
  { value: 'Medium', label: __('Medium') },
  { value: 'Low', label: __('Low') },
]
const choices = computed(() =>
  props.pickable.filter((h) => !props.form.hosts.some((x) => x.host === h.name)).map((h) => ({ value: h.name, label: h.display_name })),
)
const picked = ref<string | number | null>(null)
function add(v: string | number | null) {
  const h = props.pickable.find((x) => x.name === v)
  if (!h) return
  props.form.hosts.push({
    host: h.name,
    display_name: h.display_name,
    role: props.form.kind === 'Collective' ? 'Fixed' : 'Rotating',
    priority: 'Medium',
    weight: 100,
  })
  picked.value = null
}
const initials = (n: string) => n.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase() || '?'
</script>

<template>
  <div class="grid gap-4" data-testid="tab-team">
    <p v-if="form.kind === 'One-on-one' || form.kind === 'Group'" class="rounded-md bg-subtle p-3 text-sm text-ink-muted">
      {{ __('Hosts only matter for round robin and collective types. Change the kind on the Details tab to use them.') }}
    </p>

    <div v-if="form.hosts.length" class="grid gap-2" role="list" :aria-label="__('Hosts')">
      <div
        v-for="(h, i) in form.hosts"
        :key="h.host"
        role="listitem"
        class="grid items-end gap-2 rounded-md border border-line bg-surface p-3"
        :class="showRotation ? 'md:grid-cols-[minmax(0,1.4fr)_1fr_1fr_6rem_auto]' : 'grid-cols-[1fr_auto] items-center'"
        :data-testid="'host-' + i"
      >
        <div class="flex min-w-0 items-center gap-2">
          <span class="inline-flex size-8 shrink-0 items-center justify-center rounded-full bg-primary-light text-xs font-bold text-primary-strong" aria-hidden="true">{{ initials(h.display_name) }}</span>
          <span class="truncate text-sm font-semibold text-ink">{{ h.display_name }}</span>
        </div>
        <template v-if="showRotation">
          <UiSelect v-model="h.role" :options="ROLE" :label="__('Role')" :data-testid="'host-role-' + i" />
          <UiSelect v-model="h.priority" :options="PRIORITY" :label="__('Priority')" :disabled="h.role === 'Fixed'" :data-testid="'host-priority-' + i" />
          <UiInput
            :model-value="Number.isFinite(h.weight) ? h.weight : ''"
            type="number"
            inputmode="numeric"
            min="1"
            max="1000"
            :label="__('Weight')"
            :error="errors['hosts.' + i + '.weight']"
            :data-testid="'host-weight-' + i"
            @update:model-value="(v: string) => (h.weight = v === '' ? NaN : Number(v))"
          />
        </template>
        <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Remove {0}', [h.display_name])" :data-testid="'host-remove-' + i" @click="form.hosts.splice(i, 1)">
          <span class="lucide-x size-4" aria-hidden="true"></span>
        </button>
      </div>
    </div>
    <p v-else class="text-sm text-ink-muted" data-testid="hosts-empty">{{ __('No hosts yet.') }}</p>
    <p v-if="errors.hosts" class="form-error">{{ errors.hosts }}</p>

    <UiCombobox
      v-model="picked"
      :options="choices"
      :label="__('Add host')"
      :placeholder="__('Search by name')"
      :empty-text="__('No more hosts to add.')"
      data-testid="host-add"
      @update:model-value="add"
    />

    <p v-if="showRotation" class="rounded-md bg-subtle p-3 text-sm text-ink-muted" data-testid="rule-text">{{ rule }}</p>
  </div>
</template>
