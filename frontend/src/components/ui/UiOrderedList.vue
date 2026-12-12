<script setup lang="ts" generic="T">
// UiOrderedList: a short list whose order means something (round robin turns, tie-breaking), with Move up, Move down
// and Remove buttons on each row (assignment rules A-11; 44-ux.md §2.4 rule dialog hosts and §5 Team tab hosts).
// Reka: https://reka-ui.com/docs/utilities/primitive (Primitive as ul; the buttons are UiButton, the status is
//   UiVisuallyHidden, the avatar UiAvatar). Reka has no reorder part; drag and drop is left out on purpose (2.5.7
//   Dragging Movements: every move is a single-pointer button).
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/button/ for each control, in a labelled list (role list, read in
//   order). Not the rearrangeable listbox (https://www.w3.org/WAI/ARIA/apg/patterns/listbox/examples/listbox-rearrangeable/):
//   the rows are not selectable, so plain buttons are the simpler pattern.
// Keyboard: every button is its own Tab stop; Enter or Space acts. After a move, focus stays on the same button, now
//   in the moved row. Move up on the first row and Move down on the last are aria-disabled="true": they stay
//   focusable and do nothing, so focus is never lost. After Remove, focus moves to the next row's Remove button, or
//   the previous row's; when the list becomes empty the component emits `empty` and the screen moves focus (to its
//   "Add a host" field). A polite status says "{0} is now number {1} of {2}." after a move and "{0} removed." after a
//   remove.
//
//   <UiOrderedList v-model="form.hosts" item-key="host" item-label="display_name" :label="__('Hosts')"
//                  testid="rf-host" numbered @empty="focusAdd">
//     <template #below="{ item, index }"><p v-if="rowError(item)" :data-testid="'rf-host-error-' + index">...</p></template>
//     <template #empty><p data-testid="rf-hosts-empty">{{ __('No hosts yet.') }}</p></template>
//   </UiOrderedList>
//
// Props: modelValue (the rows; a new array is emitted on every move or remove, the objects themselves are kept),
//   itemKey and itemLabel (a field name or a function; defaults 'value' and 'label'; the label names the buttons and
//   the status), itemImage (field name or function for the avatar picture; default 'photo', so a row's `photo` shows
//   and a row without one shows its initials; pass a function returning '' to always show initials), label (the
//   list's accessible name), testid (prefix: rows `<testid>-<i>`, buttons `<testid>-up-<i>`, `<testid>-down-<i>`, `<testid>-remove-<i>`),
//   statusTestid (default `<testid>s-status`, so 'rf-host' gives 'rf-hosts-status' and 'host' gives 'hosts-status'),
//   movable (true; false hides Move up and Move down, e.g. a collective event type), removable (true), numbered
//   (false; the position number, tabular and aria-hidden: the list semantics read the order), avatar (true; the
//   row's picture, or its initials when it has none; decorative: the name is written beside it), size (button
//   size, 'sm'), disabled (every button natively disabled, e.g. while saving).
// Slots ({ item, index }): `item` replaces the name; `controls` sits between the name and the buttons (a role
//   select); `below` is a full-width line under the row (a row error). `empty` shows when there are no rows.
// Events: update:modelValue (rows), move ({ item, from, to }), remove ({ item, index }), empty (the last row was
//   removed). Attributes (data-testid, class) land on the list element.
// Rows are 48 px tall (56 px under a coarse pointer); a hairline between rows; logical properties only (RTL-safe).
import { nextTick, ref } from 'vue'
import { Primitive } from 'reka-ui'
import { __ } from '@/i18n'
import UiAvatar from './UiAvatar.vue'
import UiButton from './UiButton.vue'
import UiVisuallyHidden from './UiVisuallyHidden.vue'
import type { UiSize } from './types'

type Field<R> = string | ((item: R) => string | null | undefined)

defineOptions({ name: 'UiOrderedList', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue: T[]
    itemKey?: Field<T>
    itemLabel?: Field<T>
    itemImage?: Field<T>
    label?: string
    testid?: string
    statusTestid?: string
    movable?: boolean
    removable?: boolean
    numbered?: boolean
    avatar?: boolean
    size?: UiSize
    disabled?: boolean
  }>(),
  {
    itemKey: 'value',
    itemLabel: 'label',
    itemImage: 'photo',
    label: undefined,
    testid: undefined,
    statusTestid: undefined,
    movable: true,
    removable: true,
    numbered: false,
    avatar: true,
    size: 'sm',
    disabled: false,
  },
)

const emit = defineEmits<{
  'update:modelValue': [T[]]
  move: [{ item: T; from: number; to: number }]
  remove: [{ item: T; index: number }]
  empty: []
}>()

defineSlots<{
  item?: (p: { item: T; index: number }) => unknown
  controls?: (p: { item: T; index: number }) => unknown
  below?: (p: { item: T; index: number }) => unknown
  empty?: () => unknown
}>()

function read(item: T, pick: Field<T> | undefined): string {
  if (!pick) return ''
  const v = typeof pick === 'function' ? pick(item) : (item as Record<string, unknown> | null)?.[pick]
  return v == null ? '' : String(v)
}
const keyOf = (item: T, i: number) => read(item, props.itemKey) || String(i)
const labelOf = (item: T) => read(item, props.itemLabel)
const imageOf = (item: T) => (props.itemImage ? read(item, props.itemImage) || null : null)
const tid = (part: string, i: number) => (props.testid ? `${props.testid}-${part}${i}` : undefined)
const statusId = () => props.statusTestid ?? (props.testid ? `${props.testid}s-status` : undefined)

const root = ref<HTMLElement | null>(null)
const status = ref('')

function announce(text: string) {
  status.value = ''
  nextTick(() => (status.value = text))
}
function focusAction(action: 'up' | 'down' | 'remove', index: number) {
  nextTick(() => {
    root.value?.querySelector<HTMLElement>(`[data-ol-action="${action}"][data-ol-index="${index}"]`)?.focus()
  })
}

function move(i: number, delta: -1 | 1) {
  const rows = props.modelValue
  const to = i + delta
  if (props.disabled || to < 0 || to >= rows.length) return // aria-disabled end: focus stays, nothing happens
  const next = rows.slice()
  const [item] = next.splice(i, 1)
  next.splice(to, 0, item)
  emit('update:modelValue', next)
  emit('move', { item, from: i, to })
  announce(__('{0} is now number {1} of {2}.', [labelOf(item), to + 1, rows.length]))
  focusAction(delta < 0 ? 'up' : 'down', to)
}

function remove(i: number) {
  if (props.disabled) return
  const next = props.modelValue.slice()
  const [item] = next.splice(i, 1)
  emit('update:modelValue', next)
  emit('remove', { item, index: i })
  announce(__('{0} removed.', [labelOf(item)]))
  if (next.length) focusAction('remove', Math.min(i, next.length - 1))
  else emit('empty')
}
</script>

<template>
  <div ref="root" class="ui-ordered-list">
    <Primitive
      v-if="modelValue.length"
      as="ul"
      role="list"
      :aria-label="label"
      v-bind="$attrs"
      class="flex flex-col divide-y divide-line"
    >
      <li v-for="(item, i) in modelValue" :key="keyOf(item, i)" class="flex flex-col" :data-testid="tid('', i)">
        <div class="flex min-h-12 items-center gap-3 [@media(pointer:coarse)]:min-h-14">
          <span v-if="numbered" class="w-5 shrink-0 text-end text-sm tabular-nums text-ink-2" aria-hidden="true">{{ i + 1 }}</span>
          <UiAvatar v-if="avatar" :name="labelOf(item)" :src="imageOf(item)" size="md" decorative />
          <div class="min-w-0 flex-1">
            <slot name="item" :item="item" :index="i">
              <span class="block truncate text-sm font-medium text-ink">{{ labelOf(item) }}</span>
            </slot>
          </div>
          <slot name="controls" :item="item" :index="i" />
          <div v-if="movable || removable" class="flex shrink-0 items-center gap-1">
            <template v-if="movable">
              <UiButton
                variant="quiet"
                icon="lucide-arrow-up"
                :size="size"
                :disabled="disabled"
                :aria-label="__('Move {0} up', [labelOf(item)])"
                :aria-disabled="i === 0 ? 'true' : undefined"
                data-ol-action="up"
                :data-ol-index="i"
                :data-testid="tid('up-', i)"
                @click="move(i, -1)"
              />
              <UiButton
                variant="quiet"
                icon="lucide-arrow-down"
                :size="size"
                :disabled="disabled"
                :aria-label="__('Move {0} down', [labelOf(item)])"
                :aria-disabled="i === modelValue.length - 1 ? 'true' : undefined"
                data-ol-action="down"
                :data-ol-index="i"
                :data-testid="tid('down-', i)"
                @click="move(i, 1)"
              />
            </template>
            <UiButton
              v-if="removable"
              variant="quiet"
              icon="lucide-x"
              :size="size"
              :disabled="disabled"
              :aria-label="__('Remove {0}', [labelOf(item)])"
              data-ol-action="remove"
              :data-ol-index="i"
              :data-testid="tid('remove-', i)"
              @click="remove(i)"
            />
          </div>
        </div>
        <slot name="below" :item="item" :index="i" />
      </li>
    </Primitive>
    <slot v-else name="empty" />
    <UiVisuallyHidden role="status" aria-live="polite" :data-testid="statusId()">{{ status }}</UiVisuallyHidden>
  </div>
</template>
