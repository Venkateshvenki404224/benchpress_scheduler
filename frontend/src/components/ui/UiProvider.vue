<script lang="ts">
// UiProvider: the root of both shells (App.vue). Wraps everything in Reka's ConfigProvider and ToastProvider.
// Reka: https://reka-ui.com/docs/utilities/config-provider (and https://reka-ui.com/docs/components/toast for the
//   ToastProvider it also holds; UiToaster renders the toasts)
// APG: none (configuration: renders no element and no control)
//   WAI: https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html (dir and lang)
// Keyboard: None of its own. Sets dir, locale and the translated built-in labels (through __()) for every Reka part
//   below it; F8 moves focus to the toasts (UiToaster's viewport).
// Embed: with `embed` (route meta.embed under /book/e/..., or boot.embed) every portalled part (dialog, popover,
//   select, menu, tooltip ...) renders inside the guest root (GUEST_ROOT_SELECTOR), so the height GuestShell posts
//   covers open popups. Outside an embed they go to <body> as before.
//   <UiProvider :embed="isEmbed"> <UiToaster /> <RouterView /> </UiProvider>
/** Where popups go inside an embed: the guest root whose height GuestShell posts to the parent page (31 2.5.5). */
export const GUEST_ROOT_SELECTOR = '[data-testid="guest-shell"]'

const RTL = new Set(['ar', 'arc', 'ckb', 'dv', 'fa', 'he', 'ku', 'ps', 'sd', 'ug', 'ur', 'yi'])

/** 'ar', 'he-IL', 'fa' ... read right to left. */
export function dirOf(locale: string): 'ltr' | 'rtl' {
  return RTL.has(String(locale || '').toLowerCase().split(/[-_]/)[0]) ? 'rtl' : 'ltr'
}
</script>

<script setup lang="ts">
import { computed } from 'vue'
import { ConfigProvider, ToastProvider } from 'reka-ui'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { TOAST_DURATION, toastManager } from './toastManager'

defineOptions({ name: 'UiProvider' })

const props = withDefaults(
  defineProps<{
    /** Keep popups inside the guest root (an embedded booking page). */
    embed?: boolean
    /** BCP 47 tag; default boot.lang, else 'en'. */
    locale?: string
    /** Reading direction; default from the locale. */
    dir?: 'ltr' | 'rtl'
  }>(),
  { embed: false, locale: undefined, dir: undefined },
)

const locale = computed(() => props.locale || boot.lang || 'en')
const dir = computed(() => props.dir || dirOf(locale.value))
const teleportTo = computed(() => (props.embed ? GUEST_ROOT_SELECTOR : undefined))

// What Reka says to assistive technology on its own, through __() so it is translated with the rest. {name} is
// Reka's placeholder (it fills it); __() only fills {0}, {1} ..., so these pass through untouched.
const translations = {
  calendarLabel: __('Date'),
  calendarPrev: __('Previous month'),
  calendarNext: __('Next month'),
  comboboxTrigger: __('Show options'),
  numberFieldRoleDescription: __('Number field'),
  numberFieldIncrement: __('Increase'),
  numberFieldDecrement: __('Decrease'),
  paginationLabel: __('Pages'),
  paginationFirst: __('First page'),
  paginationPrev: __('Previous page'),
  paginationNext: __('Next page'),
  paginationLast: __('Last page'),
  paginationPage: __('Page {page}'),
  stepperLabel: __('Steps'),
  stepperAnnouncement: __('Step {step} of {total}'),
  tagGroupRemove: __('Remove'),
  colorSwatchRoleDescription: __('colour swatch'),
  toastLabel: __('Notification'),
  toastViewportLabel: __('Notifications ({hotkey})'),
}
</script>

<template>
  <ConfigProvider :dir="dir" :locale="locale" :teleport-to="teleportTo" :translations="translations">
    <ToastProvider :toast-manager="toastManager" :duration="TOAST_DURATION" :limit="3" disable-swipe>
      <slot />
    </ToastProvider>
  </ConfigProvider>
</template>
