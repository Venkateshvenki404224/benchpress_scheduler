<script setup lang="ts">
// UiSeparator: a hairline between groups of content (menu groups, sections of a sheet). Use spacing first; a line only
// where two groups would otherwise run together.
// Reka: https://reka-ui.com/docs/components/separator
//   parts: Separator
// APG: none (a static separator is not focusable; role="separator" with aria-orientation, or role="none" when
//   decorative: https://www.w3.org/TR/wai-aria-1.2/#separator)
//   WAI: https://www.w3.org/WAI/ARIA/apg/practices/structural-roles/
// Keyboard: None.
//
//   <UiSeparator />                                   a horizontal 1 px line in the `line` colour
//   <UiSeparator orientation="vertical" decorative /> between two inline groups, hidden from screen readers
//
// Props: orientation ('horizontal' | 'vertical'), decorative (false: it is announced as a separator; true: role none).
// Attributes (data-testid, class: for spacing such as my-4) land on the line.
import { Separator } from 'reka-ui'

defineOptions({ name: 'UiSeparator' })

withDefaults(defineProps<{ orientation?: 'horizontal' | 'vertical'; decorative?: boolean }>(), {
  orientation: 'horizontal',
  decorative: false,
})
</script>

<template>
  <Separator
    :orientation="orientation"
    :decorative="decorative"
    class="shrink-0 border-0 bg-line"
    :class="orientation === 'vertical' ? 'w-px self-stretch' : 'h-px w-full'"
  />
</template>
