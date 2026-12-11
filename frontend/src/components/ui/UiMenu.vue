<script setup lang="ts">
// UiMenu: a menu of actions or choices behind a button (the user menu, "New event type", a row's actions).
// Reka: https://reka-ui.com/docs/components/dropdown-menu
//   parts: DropdownMenu (Root non-modal, Trigger as-child, Portal, Content, Group, Label, Item, RadioGroup, RadioItem,
//   Separator)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/
// Keyboard: Enter, Space or Down on the trigger opens it on the first item (Up: on the last); Up and Down move;
//   Home and End jump; typing jumps to a match; Enter or Space picks; Escape closes and focus returns to the trigger.
//
//   <UiMenu :groups="groups" align="end" content-class="w-64" :aria-label="__('User menu')">
//     <template #trigger><UiButton icon="lucide-ellipsis" :aria-label="__('Actions')" /></template>
//     <template #header>...a block above the first group...</template>
//   </UiMenu>
//
// Props kept: groups (UiMenuGroup[]: label, radio, items, footnote), align (end), contentClass (w-64), ariaLabel;
//   v-model:open. A group with `radio: true` renders its items as menuitemradio (aria-checked = item.checked). An item
//   has label, hint, icon or image, title, testid (its data-testid), disabled, checked and onSelect. The menu flips
//   sides, then along its axis, when there is no room, and keeps 8 px from the viewport edge.
import { computed, ref } from 'vue'
import {
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuRoot,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from 'reka-ui'
import { trackOpenPopup } from './trackOpenPopup'

import type { UiMenuGroup, UiMenuItem } from './types'

defineOptions({ name: 'UiMenu' })

const props = withDefaults(
  defineProps<{
    groups: UiMenuGroup[]
    align?: 'start' | 'center' | 'end'
    contentClass?: string
    ariaLabel?: string
  }>(),
  { align: 'end', contentClass: 'w-64' },
)
const open = defineModel<boolean>('open', { default: false })

const shown = computed(() => props.groups.filter((g) => g.items.length || g.footnote))
const keyOf = (it: UiMenuItem, i: number) => it.key || it.testid || it.label + i
const radioValue = (g: UiMenuGroup) => {
  const i = g.items.findIndex((it) => it.checked)
  return i >= 0 ? keyOf(g.items[i], i) : ''
}

const content = ref()
trackOpenPopup(() => open.value, () => content.value)
</script>

<template>
  <DropdownMenuRoot v-model:open="open" :modal="false">
    <DropdownMenuTrigger as-child>
      <slot name="trigger" :open="open" />
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent
        ref="content"
        :align="align"
        :side-offset="6"
        :avoid-collisions="true"
        :collision-padding="8"
        fallback-axis-side-direction="start"
        :aria-label="ariaLabel"
        class="z-[calc(var(--z-modal)+1)] max-h-[var(--reka-dropdown-menu-content-available-height)] max-w-[calc(100vw-1rem)] overflow-auto rounded-control border border-line bg-paper-2 py-1 text-ink shadow-2 motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        :class="contentClass"
      >
        <slot name="header" />
        <template v-for="(g, gi) in shown" :key="gi">
          <DropdownMenuSeparator v-if="gi > 0 || $slots.header" class="my-1 h-px bg-line" />
          <DropdownMenuLabel v-if="g.label" class="px-3 pb-1 pt-2 text-xs font-medium text-ink-2">{{ g.label }}</DropdownMenuLabel>
          <DropdownMenuRadioGroup v-if="g.radio" :model-value="radioValue(g)">
            <DropdownMenuRadioItem
              v-for="(it, i) in g.items"
              :key="keyOf(it, i)"
              :value="keyOf(it, i)"
              :disabled="it.disabled"
              :title="it.title"
              :aria-label="it.title"
              :data-testid="it.testid"
              class="relative mx-1 flex min-h-9 cursor-default select-none items-center gap-2 rounded-control px-2 text-sm text-ink outline-none data-[disabled]:cursor-not-allowed data-[highlighted]:bg-accent-soft data-[state=checked]:font-semibold data-[disabled]:text-ink-2 [@media(pointer:coarse)]:min-h-11"
              @select="it.onSelect && it.onSelect()"
            >
              <span v-if="it.icon" class="size-4 shrink-0 text-ink-2" :class="it.icon" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 truncate">{{ it.label }}<span v-if="it.hint" class="ms-1 text-xs font-normal text-ink-2">{{ it.hint }}</span></span>
              <span v-if="it.checked" class="lucide-check size-4 shrink-0 text-accent-text" aria-hidden="true"></span>
            </DropdownMenuRadioItem>
          </DropdownMenuRadioGroup>
          <DropdownMenuGroup v-else>
            <DropdownMenuItem
              v-for="(it, i) in g.items"
              :key="keyOf(it, i)"
              :disabled="it.disabled"
              :title="it.title"
              :data-testid="it.testid"
              class="relative mx-1 flex min-h-9 cursor-default select-none items-center gap-2 rounded-control px-2 text-sm text-ink outline-none data-[disabled]:cursor-not-allowed data-[highlighted]:bg-accent-soft data-[disabled]:text-ink-2 [@media(pointer:coarse)]:min-h-11"
              @select="it.onSelect && it.onSelect()"
            >
              <img v-if="it.image" :src="it.image" alt="" class="size-5 shrink-0 rounded-control object-contain" />
              <span v-else-if="it.icon" class="size-4 shrink-0 text-ink-2" :class="it.icon" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 truncate">{{ it.label }}<span v-if="it.hint" class="ms-1 text-xs font-normal text-ink-2">{{ it.hint }}</span></span>
            </DropdownMenuItem>
          </DropdownMenuGroup>
          <p v-if="g.footnote" class="px-3 py-1 text-xs text-ink-2">{{ g.footnote }}</p>
        </template>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
