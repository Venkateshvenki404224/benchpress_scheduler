<script setup lang="ts">
// Vristo dropdown on reka-ui's DropdownMenu (components.md §2): `dropdown-menu`, `dropdown-item`, `dropdown-label`,
// `dropdown-sep`. Replaces frappe-ui's <Dropdown>. Used by the user menu and the branch switcher.
//   <UiMenu :groups="groups" align="end" content-class="w-64" aria-label="User menu">
//     <template #trigger><button class="...">...</button></template>
//     <template #header>...a block above the first group...</template>
//   </UiMenu>
// A group with `radio: true` renders its items as menuitemradio (aria-checked = item.checked). Arrow keys move,
// Enter/Space pick, Esc closes and returns focus to the trigger (reka-ui).
import { computed } from 'vue'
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

import type { UiMenuGroup, UiMenuItem } from './types'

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
</script>

<template>
  <DropdownMenuRoot v-model:open="open" :modal="false">
    <DropdownMenuTrigger as-child>
      <slot name="trigger" :open="open" />
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent
        :align="align"
        :side-offset="6"
        :collision-padding="8"
        :aria-label="ariaLabel"
        class="dropdown-menu !static z-bc-dialog mt-0 max-w-[calc(100vw-1rem)] motion-safe:animate-bc-in"
        :class="contentClass"
      >
        <slot name="header" />
        <template v-for="(g, gi) in shown" :key="gi">
          <DropdownMenuSeparator v-if="gi > 0 || $slots.header" class="dropdown-sep" />
          <DropdownMenuLabel v-if="g.label" class="dropdown-label">{{ g.label }}</DropdownMenuLabel>
          <DropdownMenuRadioGroup v-if="g.radio" :model-value="radioValue(g)">
            <DropdownMenuRadioItem
              v-for="(it, i) in g.items"
              :key="keyOf(it, i)"
              :value="keyOf(it, i)"
              :disabled="it.disabled"
              :title="it.title"
              :aria-label="it.title"
              :data-testid="it.testid"
              class="dropdown-item data-[highlighted]:bg-primary/10 data-[highlighted]:text-primary"
              @select="it.onSelect && it.onSelect()"
            >
              <span v-if="it.icon" class="size-4 shrink-0" :class="[it.icon, it.checked ? 'text-primary' : 'text-ink-faint']" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 truncate">{{ it.label }}<span v-if="it.hint" class="ml-1 text-xs font-normal text-ink-faint">{{ it.hint }}</span></span>
              <span v-if="it.checked" class="lucide-check size-4 shrink-0 text-primary" aria-hidden="true"></span>
            </DropdownMenuRadioItem>
          </DropdownMenuRadioGroup>
          <DropdownMenuGroup v-else>
            <DropdownMenuItem
              v-for="(it, i) in g.items"
              :key="keyOf(it, i)"
              :disabled="it.disabled"
              :title="it.title"
              :data-testid="it.testid"
              class="dropdown-item data-[highlighted]:bg-primary/10 data-[highlighted]:text-primary"
              @select="it.onSelect && it.onSelect()"
            >
              <img v-if="it.image" :src="it.image" alt="" class="size-5 shrink-0 rounded object-contain" />
              <span v-else-if="it.icon" class="size-4 shrink-0" :class="it.icon" aria-hidden="true"></span>
              <span class="min-w-0 flex-1 truncate">{{ it.label }}<span v-if="it.hint" class="ml-1 text-xs font-normal text-ink-faint">{{ it.hint }}</span></span>
            </DropdownMenuItem>
          </DropdownMenuGroup>
          <p v-if="g.footnote" class="px-4 py-1 text-xs text-ink-faint">{{ g.footnote }}</p>
        </template>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
