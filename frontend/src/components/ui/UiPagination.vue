<script setup lang="ts">
// UiPagination: move between pages of a long list (the Activity log). A nav landmark named "Pages" with Previous,
// the page numbers (the current one marked aria-current="page") and Next.
// Reka: https://reka-ui.com/docs/components/pagination
//   parts: Pagination (PaginationRoot as nav, PaginationList, PaginationListItem, PaginationEllipsis,
//   PaginationPrev, PaginationNext); Previous and Next render through UiButton (as-child).
// APG: none (a nav landmark with aria-current on the page; https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/)
// Keyboard: Tab moves through Previous, the page buttons and Next; Enter or Space goes to the page. Previous on the
//   first page and Next on the last are disabled and skipped.
//
//   <UiPagination v-model:page="page" :total="total" :items-per-page="20" prev-testid="log-prev"
//     next-testid="log-next" data-testid="log-pages" />
//
// Props: page (v-model:page, from 1), total (items), itemsPerPage, siblingCount (1), showEdges (true: first and last
//   page always shown, with an ellipsis between), compact (only Previous, "Page {0} of {1}" and Next; below 640 px
//   that is always the layout), disabled, size (UiButton's), prevTestid, nextTestid. Built-in names ("Pages",
//   "Previous page", "Page 3") come from UiProvider through __(). Each page button has data-page="<n>".
// Nothing renders when there is only one page. data-testid and other attributes land on the nav.
import { computed } from 'vue'
import { PaginationEllipsis, PaginationList, PaginationListItem, PaginationNext, PaginationPrev, PaginationRoot } from 'reka-ui'
import { __ } from '@/i18n'
import UiButton from './UiButton.vue'
import type { UiSize } from './types'

defineOptions({ name: 'UiPagination' })

const props = withDefaults(
  defineProps<{
    page?: number
    total: number
    itemsPerPage: number
    siblingCount?: number
    showEdges?: boolean
    compact?: boolean
    disabled?: boolean
    size?: UiSize
    prevTestid?: string
    nextTestid?: string
  }>(),
  { page: 1, siblingCount: 1, showEdges: true, size: 'sm' },
)
const emit = defineEmits<{ 'update:page': [number] }>()

const pages = computed(() => Math.max(1, Math.ceil((props.total || 0) / Math.max(1, props.itemsPerPage))))
</script>

<template>
  <PaginationRoot
    v-if="pages > 1"
    :page="page"
    :total="total"
    :items-per-page="itemsPerPage"
    :sibling-count="siblingCount"
    :show-edges="showEdges"
    :disabled="disabled"
    :aria-label="__('Pages')"
    class="flex min-w-0 items-center justify-between gap-2"
    @update:page="(p: number) => emit('update:page', p)"
  >
    <PaginationList v-slot="{ items }" class="flex min-w-0 flex-1 items-center justify-between gap-2 sm:justify-start">
      <PaginationPrev as-child>
        <UiButton :label="__('Previous')" icon="lucide-chevron-left" :size="size" :data-testid="prevTestid" />
      </PaginationPrev>
      <span class="text-sm tabular-nums text-ink-2" :class="compact ? '' : 'sm:hidden'" data-part="status">{{
        __('Page {0} of {1}', [page, pages])
      }}</span>
      <span v-if="!compact" class="hidden items-center gap-1 sm:flex">
        <template v-for="(item, index) in items" :key="item.type === 'page' ? 'p' + item.value : 'e' + index">
          <PaginationListItem
            v-if="item.type === 'page'"
            :value="item.value"
            :data-page="item.value"
            class="inline-flex min-h-8 min-w-8 items-center justify-center rounded-control border border-transparent px-2 text-sm tabular-nums text-ink-2 transition-colors duration-micro hover:bg-sunk hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus disabled:cursor-not-allowed disabled:opacity-60 aria-[current=page]:border-edge aria-[current=page]:bg-paper-2 aria-[current=page]:font-semibold aria-[current=page]:text-ink [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:min-w-11"
            >{{ item.value }}</PaginationListItem
          >
          <PaginationEllipsis v-else class="inline-flex min-w-6 items-center justify-center text-sm text-ink-2">…</PaginationEllipsis>
        </template>
      </span>
      <PaginationNext as-child>
        <UiButton :label="__('Next')" icon-right="lucide-chevron-right" :size="size" :data-testid="nextTestid" />
      </PaginationNext>
    </PaginationList>
  </PaginationRoot>
</template>
