<script setup lang="ts">
// One event type in the list (44-ux-spec.md section 6.1): a paper-2 panel with a hairline and no shadow. Title row:
// an 8 px dot in the type's colour (decorative, the title names it), the title as a link to the editor, "Off" when the
// type is off, and the actions menu (Edit, Duplicate, Preview, Delete). Then the meta line, the owner for team and
// all views, and the booking path. Footer: the switch (labelled On or Off, as it stands, 0.2.1) and "Copy link".
// Copy shows its own result on the button for 4 s (polite); a blocked clipboard says so under the path and selects
// it. No toast (ux spec section 10, row 20).
import { __ } from '@/i18n'
import { computed, ref } from 'vue'
import { UiBadge, UiButton, UiLink, UiMenu, UiSwitch, type UiMenuGroup } from '@/components/ui'
import { absoluteUrl, useCopy } from './clipboard'
import { kindLabel } from './model'

export interface EventTypeRowData {
  name: string
  title: string
  slug: string
  route_key: string
  url: string
  kind: string
  duration_minutes: number
  color: string
  is_active: number | boolean
  owner_label: string
  upcoming?: number // bookings still to come; they stay valid when the type is turned off (R-08)
  requires_confirmation?: number | boolean
}
const props = defineProps<{ row: EventTypeRowData; showOwner?: boolean; busy?: boolean }>()
const emit = defineEmits<{ toggle: [boolean]; edit: []; duplicate: []; preview: []; remove: [] }>()

const active = computed(() => !!props.row.is_active)
const meta = computed(() => {
  const base = __('{0} min, {1}', [props.row.duration_minutes, kindLabel(props.row.kind)])
  return props.row.requires_confirmation ? __('{0}, needs your confirmation', [base]) : base
})
const editPath = computed(() => '/event-types/' + encodeURIComponent(props.row.name))
// The path breaks only after a "/" (44-ux-spec.md section 2.7): a <wbr> after each one, so the text stays the path.
const pathParts = computed(() => props.row.url.split(/(?<=\/)/))

const groups = computed<UiMenuGroup[]>(() => [
  {
    items: [
      { label: __('Edit'), icon: 'lucide-pencil', testid: 'menu-edit', onSelect: () => emit('edit') },
      { label: __('Duplicate'), icon: 'lucide-copy-plus', testid: 'menu-duplicate', onSelect: () => emit('duplicate') },
      { label: __('Preview'), icon: 'lucide-external-link', testid: 'menu-preview', onSelect: () => emit('preview') },
    ],
  },
  { items: [{ label: __('Delete'), icon: 'lucide-trash-2', testid: 'menu-delete', onSelect: () => emit('remove') }] },
])

const pathEl = ref<HTMLElement | null>(null)
const { copied, failed: copyFailed, copy: copyIt } = useCopy()
const copy = () => copyIt(absoluteUrl(props.row.url), pathEl.value)
</script>

<template>
  <article class="flex min-w-0 flex-col rounded-surface border border-line bg-paper-2" :data-testid="'et-card-' + row.name" :data-active="active ? '1' : '0'">
    <div class="flex flex-1 flex-col gap-1 px-5 pb-4 pt-4">
      <div class="flex items-start gap-2">
        <span class="mt-2.5 size-2 shrink-0 rounded-full" :style="{ backgroundColor: row.color }" aria-hidden="true"></span>
        <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1 pt-1">
          <UiLink :to="editPath" plain tone="ink" class="min-w-0 break-words text-md font-semibold hover:underline" :class="active ? 'text-ink' : 'text-ink-2'" data-testid="card-title">{{
            row.title
          }}</UiLink>
          <UiBadge v-if="!active" :label="__('Off')" data-testid="off-badge" />
        </div>
        <UiMenu :groups="groups" align="end" content-class="w-44" :aria-label="__('Actions for {0}', [row.title])">
          <template #trigger>
            <UiButton variant="quiet" icon="lucide-ellipsis" class="-me-2 shrink-0" :aria-label="__('Actions for {0}', [row.title])" :data-testid="'menu-' + row.name" />
          </template>
        </UiMenu>
      </div>
      <div class="flex flex-col gap-1 ps-4">
        <p class="text-sm tabular-nums text-ink-2" data-testid="card-meta">{{ meta }}</p>
        <p v-if="showOwner && row.owner_label" class="text-sm text-ink-2" data-testid="card-owner">{{ row.owner_label }}</p>
        <p ref="pathEl" class="text-sm text-ink-2" data-testid="card-link"><template v-for="(part, i) in pathParts" :key="i">{{ part }}<wbr /></template></p>
        <p v-if="copyFailed" class="text-sm text-danger" role="status" data-testid="copy-failed">{{ __('Could not copy. Select the link and copy it yourself.') }}</p>
      </div>
    </div>
    <div class="flex items-center justify-between gap-2 border-t border-line px-5 py-1">
      <UiSwitch
        :model-value="active"
        :label="active ? __('On') : __('Off')"
        :disabled="busy"
        :aria-label="__('{0} can be booked', [row.title])"
        :data-testid="'active-' + row.name"
        @update:model-value="(v: boolean) => emit('toggle', v)"
      />
      <UiButton variant="quiet" size="sm" :icon="copied ? 'lucide-check' : 'lucide-copy'" class="-me-2" :data-testid="'copy-' + row.name" @click="copy">
        <span aria-live="polite">{{ copied ? __('Link copied') : __('Copy link') }}</span>
      </UiButton>
    </div>
  </article>
</template>
