<script setup lang="ts" generic="Row extends Record<string, any>">
// Vristo table (grey head, faint row borders): <table class="table">. For a hand-built table just use the
// classes `table` / `table-hover`; this component covers the plain "columns + rows" case.
//   <UiTable :columns="[{ key: 'name', label: 'Medicine' }, { key: 'qty', label: 'Qty', align: 'right', num: true }]"
//            :rows="lines" row-key="item" caption="Prescription lines">
//     <template #cell-name="{ row }"><b>{{ row.name }}</b></template>
//     <template #empty>No medicines.</template>
//   </UiTable>
// `rowTestid(row)` puts a data-testid on each <tr>. `num` columns get tabular figures ("BC Figures").
import type { UiColumn } from './types'

withDefaults(
  defineProps<{
    columns: UiColumn[]
    rows: Row[]
    rowKey?: string
    hover?: boolean
    caption?: string
    rowTestid?: (row: Row, index: number) => string | undefined
    rowClass?: (row: Row, index: number) => string | undefined
  }>(),
  { hover: true },
)
const alignClass = (a?: string) => (a === 'right' ? 'text-right' : a === 'center' ? 'text-center' : 'text-left')
</script>

<template>
  <div class="overflow-x-auto">
    <table class="table" :class="hover ? 'table-hover' : ''">
      <caption v-if="caption" class="sr-only">{{ caption }}</caption>
      <thead>
        <tr>
          <th v-for="c in columns" :key="c.key" scope="col" :class="[alignClass(c.align), c.class]">{{ c.label }}</th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(row, i) in rows"
          :key="rowKey ? row[rowKey] : i"
          :data-testid="rowTestid ? rowTestid(row, i) : undefined"
          :class="rowClass ? rowClass(row, i) : undefined"
        >
          <td v-for="c in columns" :key="c.key" :class="[alignClass(c.align), c.num ? 'tabular-nums' : '', c.class]">
            <slot :name="'cell-' + c.key" :row="row" :index="i" :value="row[c.key]">{{ row[c.key] }}</slot>
          </td>
        </tr>
        <tr v-if="!rows.length && $slots.empty">
          <td :colspan="columns.length" class="py-6 text-center text-ink-muted"><slot name="empty" /></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
