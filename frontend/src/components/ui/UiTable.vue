<script setup lang="ts" generic="Row extends Record<string, any>">
// UiTable: a plain "columns and rows" data table (the activity log, report breakdowns). Not a grid: rows are not
// selectable and arrow keys do nothing; controls inside cells keep their own keyboard pattern.
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (the wrapper); a native <table> inside (recorded exception a, plan RK-09a): Reka has no table
//   part and the native table is the accessible one.
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/table/
// Keyboard: None of its own (a static table); Tab reaches the controls inside cells in reading order.
//
//   <UiTable :columns="[{ key: 'title', label: __('Event type') }, { key: 'count', label: __('Bookings'), align: 'right', num: true },
//                       { key: 'actions', label: '' }]" :rows="rows" row-key="name" :caption="__('Event types')">
//     <template #cell-title="{ row }">{{ row.title }}</template>
//     <template #empty>{{ __('No event types yet.') }}</template>
//   </UiTable>
//
// Props kept: columns (UiColumn: key, label, align, num (tabular figures), class), rows, rowKey, hover, caption
//   (hidden, names the table), rowTestid(row, i) (a data-testid on each <tr>), rowClass(row, i). Slots: `cell-<key>`
//   ({row, index, value}) and `empty`. New: `stack` (default true).
// Under 640 px, with `stack`, each row restacks as a block: the naming column (UiColumn.primary, else the first) and
//   the action column (UiColumn.action, else the column keyed 'actions' or 'action') share the first line, so both
//   stay in view; every other cell follows on its own line with its column name beside it (aria-hidden: the header
//   still names the cell). Explicit table roles keep the table semantics while the display changes
//   (https://adrianroselli.com/2018/02/tables-css-display-properties-and-aria.html). With :stack="false" (a grid of
//   figures, such as a heatmap) the table keeps its columns and scrolls sideways inside its own box.
// Attributes (data-testid, class) land on the wrapper.
import { computed } from 'vue'
import { Primitive } from 'reka-ui'
import type { UiColumn } from './types'

defineOptions({ name: 'UiTable' })

const props = withDefaults(
  defineProps<{
    columns: UiColumn[]
    rows: Row[]
    rowKey?: string
    hover?: boolean
    caption?: string
    rowTestid?: (row: Row, index: number) => string | undefined
    rowClass?: (row: Row, index: number) => string | undefined
    stack?: boolean
  }>(),
  { hover: true, stack: true, rowKey: undefined, caption: undefined, rowTestid: undefined, rowClass: undefined },
)

const nameKey = computed(() => (props.columns.find((c) => c.primary) ?? props.columns[0])?.key)
const actionKey = computed(
  () => (props.columns.find((c) => c.action) ?? props.columns.find((c) => c.key === 'actions' || c.key === 'action'))?.key,
)
type Part = 'name' | 'action' | 'detail'
const partOf = (c: UiColumn): Part => (c.key === nameKey.value ? 'name' : c.key === actionKey.value && c.key !== nameKey.value ? 'action' : 'detail')

const alignClass = (a?: string) => (a === 'right' ? 'text-end' : a === 'center' ? 'text-center' : 'text-start')
// The classes for each part of a restacked row; the `max-sm:` prefix keeps them below 640 px only.
const STACK: Record<Part, string> = {
  name: 'max-sm:col-start-1 max-sm:row-start-1 max-sm:p-0 max-sm:font-medium',
  action: 'max-sm:col-start-2 max-sm:row-start-1 max-sm:p-0 max-sm:text-end',
  detail: 'max-sm:col-span-2 max-sm:flex max-sm:items-baseline max-sm:justify-between max-sm:gap-4 max-sm:p-0 max-sm:text-end',
}
const cellClass = (c: UiColumn) => {
  const part = partOf(c)
  return [
    alignClass(c.align),
    c.num ? 'tabular-nums' : '',
    props.stack ? STACK[part] : '',
    props.stack && part === 'name' && !actionKey.value ? 'max-sm:col-span-2' : '',
    c.class,
  ]
}
// Explicit roles only while the display may change (stack); a plain table needs none.
const role = (r: string) => (props.stack ? r : undefined)
</script>

<template>
  <Primitive as="div" class="min-w-0" :class="stack ? 'sm:overflow-x-auto' : 'overflow-x-auto'" :data-stack="stack ? '' : undefined">
    <table class="w-full border-collapse text-sm text-ink" :class="stack ? 'max-sm:block' : ''" :role="role('table')">
      <caption v-if="caption" class="sr-only">{{ caption }}</caption>
      <thead :class="stack ? 'max-sm:sr-only' : ''" :role="role('rowgroup')">
        <tr :role="role('row')">
          <th
            v-for="c in columns"
            :key="c.key"
            scope="col"
            :role="role('columnheader')"
            class="whitespace-nowrap border-b border-line px-3 py-2 text-xs font-medium text-ink-2"
            :class="[alignClass(c.align), c.class]"
          >
            {{ c.label }}
          </th>
        </tr>
      </thead>
      <tbody :class="stack ? 'max-sm:block' : ''" :role="role('rowgroup')">
        <tr
          v-for="(row, i) in rows"
          :key="rowKey ? row[rowKey] : i"
          :role="role('row')"
          :data-testid="rowTestid ? rowTestid(row, i) : undefined"
          class="border-b border-line transition-colors duration-micro last:border-b-0"
          :class="[
            hover ? 'hover:bg-sunk' : '',
            stack ? 'max-sm:grid max-sm:grid-cols-[minmax(0,1fr)_auto] max-sm:gap-x-3 max-sm:gap-y-1 max-sm:px-1 max-sm:py-3' : '',
            rowClass ? rowClass(row, i) : undefined,
          ]"
        >
          <td v-for="c in columns" :key="c.key" :role="role('cell')" class="px-3 py-2.5 align-top" :class="cellClass(c)">
            <template v-if="stack && partOf(c) === 'detail'">
              <span v-if="c.label" class="hidden shrink-0 text-start text-ink-2 max-sm:block" aria-hidden="true">{{ c.label }}</span>
              <div class="min-w-0">
                <slot :name="'cell-' + c.key" :row="row" :index="i" :value="row[c.key]">{{ row[c.key] }}</slot>
              </div>
            </template>
            <slot v-else :name="'cell-' + c.key" :row="row" :index="i" :value="row[c.key]">{{ row[c.key] }}</slot>
          </td>
        </tr>
        <tr v-if="!rows.length && $slots.empty" :role="role('row')" :class="stack ? 'max-sm:block' : ''">
          <td :colspan="columns.length" :role="role('cell')" class="px-3 py-6 text-center text-ink-2" :class="stack ? 'max-sm:block' : ''"><slot name="empty" /></td>
        </tr>
      </tbody>
    </table>
  </Primitive>
</template>
