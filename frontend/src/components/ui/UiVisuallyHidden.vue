<script setup lang="ts">
// UiVisuallyHidden: words for screen readers only ("Error:", "has errors", a disabled reason beside an icon). The text
// stays in the accessibility tree and in reading order; it takes no space on screen.
// Reka: https://reka-ui.com/docs/utilities/visually-hidden
//   parts: VisuallyHidden
// APG: none (text for screen readers only; https://www.w3.org/WAI/WCAG22/Techniques/css/C7)
// Keyboard: None. With feature="focusable" a focusable child (a skip link) shows itself when it takes focus.
//
//   <UiVisuallyHidden>{{ __('Error:') }}</UiVisuallyHidden>
//   <UiVisuallyHidden as="h2">{{ __('Filters') }}</UiVisuallyHidden>
//
// Props: as ('span'; any tag), feature ('focusable' default | 'fully-hidden': also hidden from screen readers, for a
// native input that only feeds a form). Attributes land on the element.
import { VisuallyHidden, type AsTag } from 'reka-ui'
import type { Component } from 'vue'

defineOptions({ name: 'UiVisuallyHidden' })

withDefaults(defineProps<{ as?: AsTag | Component; feature?: 'focusable' | 'fully-hidden' }>(), { as: 'span', feature: 'focusable' })
</script>

<template>
  <VisuallyHidden :as="as" :feature="feature"><slot /></VisuallyHidden>
</template>
