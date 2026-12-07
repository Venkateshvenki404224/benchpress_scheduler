<script setup lang="ts">
// One event type as a card (design notes 4.3): colour bar, title, "30 min · One-on-one", link line with Copy link,
// footer with the active switch (labelled On or Off, as it stands) and a menu (Edit, Duplicate, Preview, Delete). Off cards are muted with an "Off" badge.
import { __ } from '@/i18n'
import { computed } from 'vue'
import { UiMenu, UiSwitch, type UiMenuGroup } from '@/components/ui'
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
}
const props = defineProps<{ row: EventTypeRowData; showOwner?: boolean; busy?: boolean }>()
const emit = defineEmits<{ copy: []; toggle: [boolean]; edit: []; duplicate: []; preview: []; remove: [] }>()

const active = computed(() => !!props.row.is_active)
const meta = computed(() => `${__('{0} min', [props.row.duration_minutes])} · ${kindLabel(props.row.kind)}`)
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
</script>

<template>
  <article class="panel flex flex-col overflow-hidden" :data-testid="'et-card-' + row.name" :data-active="active ? '1' : '0'">
    <div class="h-1 w-full" :style="{ backgroundColor: active ? row.color : 'var(--bc-line-strong, #c8d0dc)' }" aria-hidden="true"></div>
    <div class="flex flex-1 flex-col gap-2 p-4" :class="active ? '' : 'opacity-60'">
      <div class="flex items-start justify-between gap-2">
        <RouterLink :to="'/event-types/' + encodeURIComponent(row.name)" class="min-w-0 text-base font-bold text-ink hover:text-primary focus-visible:shadow-bc-focus focus-visible:outline-none" data-testid="card-title">
          <span class="block truncate">{{ row.title }}</span>
        </RouterLink>
        <span v-if="!active" class="badge shrink-0" data-testid="off-badge">{{ __('Off') }}</span>
      </div>
      <p class="text-sm text-ink-muted" data-testid="card-meta">{{ meta }}</p>
      <p v-if="showOwner && row.owner_label" class="text-xs"><span class="badge badge-soft-primary">{{ row.owner_label }}</span></p>
      <div class="mt-auto flex items-center gap-2 pt-1">
        <p class="min-w-0 flex-1 truncate text-sm text-ink-faint" :title="row.url" data-testid="card-link">{{ row.url }}</p>
        <button type="button" class="btn btn-ghost btn-sm shrink-0 max-lg:min-h-11" :data-testid="'copy-' + row.name" @click="emit('copy')">
          <span class="lucide-copy size-4" aria-hidden="true"></span>{{ __('Copy link') }}
        </button>
      </div>
    </div>
    <div class="flex items-center justify-between gap-2 border-t border-line px-4 py-1">
      <UiSwitch
        :model-value="active"
        :label="active ? __('On') : __('Off')"
        :disabled="busy"
        :aria-label="__('Active')"
        :data-testid="'active-' + row.name"
        @update:model-value="(v: boolean) => emit('toggle', v)"
      />
      <UiMenu :groups="groups" align="end" content-class="w-44" :aria-label="__('Actions for {0}', [row.title])">
        <template #trigger>
          <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Actions for {0}', [row.title])" :data-testid="'menu-' + row.name">
            <span class="lucide-ellipsis size-5" aria-hidden="true"></span>
          </button>
        </template>
      </UiMenu>
    </div>
  </article>
</template>
