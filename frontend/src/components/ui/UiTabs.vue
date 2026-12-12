<script setup lang="ts">
// UiTabs: sections of one screen (event type editor, booking lists) or, as `segmented`, a small either/or choice
// with panels (12h / 24h). Panels come from slots named `tab-<value>`; a `label-<value>` slot replaces a label.
// Reka: https://reka-ui.com/docs/components/tabs
//   parts: Tabs (TabsRoot, TabsList, TabsTrigger, TabsContent)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/tabs/
// Keyboard: Tab enters the list on the selected tab; Left and Right move between tabs (and select them, unless
//   activation is 'manual': then Enter or Space selects); Home and End jump; Tab moves on into the panel. Disabled
//   tabs are skipped.
//
//   <UiTabs v-model="tab" :tabs="tabs" :aria-label="__('Event type sections')"><template #tab-basics>...</template></UiTabs>
//
// Props kept: modelValue, tabs ({value, label, count, disabled, disabledReason, hidden, error}), ariaLabel, variant
//   ('line': a hairline with the selected tab underlined in ink; 'segmented': a sunk track, the selected item on
//   paper-2 with an edge), activation ('automatic'), keepAlive (every panel stays mounted, hidden, so form state
//   survives). A tab with an error carries a dot plus hidden text "has errors"; a disabled reason is a tooltip plus
//   hidden text. Counts use tabular figures. On a narrow screen the line list scrolls sideways inside itself, and the
//   selected tab is scrolled into view inside the list (on mount and on every change), never the page (47 host 7).
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import UiTooltip from './UiTooltip.vue'

export interface UiTab {
  value: string
  label: string
  count?: number
  disabled?: boolean
  disabledReason?: string
  hidden?: boolean
  error?: boolean
}
defineOptions({ name: 'UiTabs' })

const props = withDefaults(
  defineProps<{
    modelValue?: string
    tabs: UiTab[]
    /** Names the tab list; `aria-label` works too. */
    ariaLabel?: string
    variant?: 'line' | 'segmented'
    activation?: 'automatic' | 'manual'
    keepAlive?: boolean
  }>(),
  { variant: 'line', activation: 'automatic', modelValue: undefined, ariaLabel: undefined },
)
defineEmits<{ 'update:modelValue': [string] }>()
const visible = computed(() => props.tabs.filter((t) => !t.hidden))
const seg = computed(() => props.variant === 'segmented')

// Keep the selected tab inside the list's visible width. Only the list's own scrollLeft moves (no scrollIntoView, which
// would also scroll the page); works the same in RTL because it compares rectangles.
const list = ref<{ $el?: HTMLElement } | null>(null)
function reveal() {
  const el = list.value?.$el
  if (!el || el.scrollWidth <= el.clientWidth) return
  const active = el.querySelector<HTMLElement>('[role="tab"][data-state="active"]')
  if (!active) return
  const box = el.getBoundingClientRect()
  const tab = active.getBoundingClientRect()
  const pad = 24
  if (tab.left < box.left) el.scrollLeft -= box.left - tab.left + pad
  else if (tab.right > box.right) el.scrollLeft += tab.right - box.right + pad
}
onMounted(() => nextTick(reveal))
watch(
  () => props.modelValue,
  () => nextTick(reveal),
)
</script>

<template>
  <TabsRoot
    :model-value="modelValue ?? visible[0]?.value"
    :activation-mode="activation"
    orientation="horizontal"
    @update:model-value="(v) => $emit('update:modelValue', String(v))"
  >
    <TabsList
      ref="list"
      :aria-label="ariaLabel"
      :data-variant="variant"
      :class="
        seg
          ? 'inline-flex max-w-full gap-0.5 overflow-x-auto rounded-control bg-sunk p-0.5'
          : 'relative flex gap-1 overflow-x-auto border-b border-line max-lg:snap-x max-lg:snap-proximity'
      "
    >
      <UiTooltip v-for="t in visible" :key="t.value" :text="t.disabledReason" :disabled="!t.disabled || !t.disabledReason" side="bottom">
        <span class="inline-flex shrink-0 snap-start">
          <TabsTrigger
            :value="t.value"
            :disabled="t.disabled"
            class="inline-flex items-center gap-1.5 whitespace-nowrap text-sm text-ink-2 transition-colors duration-micro hover:text-ink data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60 data-[state=active]:font-semibold data-[state=active]:text-ink [@media(pointer:coarse)]:min-h-11"
            :class="
              seg
                ? 'min-h-8 rounded-control border border-transparent px-3 data-[state=active]:border-edge data-[state=active]:bg-paper-2'
                : 'min-h-10 px-3 shadow-[inset_0_-2px_0_transparent] data-[state=active]:shadow-[inset_0_-2px_0_var(--color-ink)]'
            "
          >
            <slot :name="'label-' + t.value" :tab="t">{{ t.label }}</slot>
            <span v-if="t.count !== undefined" class="rounded-control bg-sunk px-1.5 text-xs font-medium tabular-nums text-ink-2">{{ t.count }}</span>
            <template v-if="t.error"
              ><span class="inline-block size-1.5 rounded-full bg-danger" aria-hidden="true"></span
              ><span class="sr-only">{{ __('has errors') }}</span></template
            >
            <span v-if="t.disabled && t.disabledReason" class="sr-only">{{ t.disabledReason }}</span>
          </TabsTrigger>
        </span>
      </UiTooltip>
    </TabsList>
    <TabsContent
      v-for="t in visible"
      :key="t.value"
      :value="t.value"
      :force-mount="keepAlive ? true : undefined"
      class="data-[state=inactive]:hidden"
    >
      <slot :name="'tab-' + t.value" />
    </TabsContent>
  </TabsRoot>
</template>
