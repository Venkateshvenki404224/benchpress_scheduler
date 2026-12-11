<script setup lang="ts">
// UiToaster: draws the toasts of lib/toast.ts. Mount it once inside UiProvider (App.vue does, for both shells).
// Reka: https://reka-ui.com/docs/components/toast
// APG: none (a toast is a status message, WCAG 2.2 4.1.3: https://www.w3.org/WAI/WCAG22/Understanding/status-messages)
// Keyboard: F8 moves focus to the toast list ("Notifications (F8)"); Tab reaches each toast's Close button; Escape
//   closes the focused toast. Toasts never take focus on their own. Hover or focus pauses the 5 s close timer.
// Announcement (Reka's announcer, role=alert): error and warning are foreground (aria-live assertive) and stay until
//   closed; success and info are background (aria-live polite) and close after 5 s. Each toast says its status in
//   words (visually hidden title) and with an icon shape, never by colour alone, and carries
//   data-toast-status="success|error|info|warning" for tests. At most 3 show; older ones wait behind them.
// Placement: bottom, inline end, the newest nearest the edge; 352 px wide, full width with a 16 px margin on a phone.
//   While an open dialog or drawer covers the inline end (the booking sheet), the list moves to the inline start so
//   it does not sit over the sheet's buttons (WCAG 2.2 2.4.11; T-39 focus.spec booking-sheet).
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ToastClose, ToastDescription, ToastRoot, ToastTitle, ToastViewport, useToastManager } from 'reka-ui'
import { __ } from '@/i18n'
import UiButton from './UiButton.vue'

defineOptions({ name: 'UiToaster' })

const { toasts } = useToastManager()
// Oldest first, so toasts that arrive in the same tick mount (and stack) in the order they were raised; the newest
// lands last in the list, nearest the screen edge, and the oldest beyond the limit of 3 waits.
const ordered = computed(() => [...toasts.value].reverse())

const STATUS: Record<string, { label: () => string; icon: string; tone: string }> = {
  success: { label: () => __('Done'), icon: 'lucide-circle-check', tone: 'text-ok' },
  info: { label: () => __('Note'), icon: 'lucide-info', tone: 'text-ink-2' },
  warning: { label: () => __('Warning'), icon: 'lucide-triangle-alert', tone: 'text-warn' },
  error: { label: () => __('Error'), icon: 'lucide-circle-alert', tone: 'text-danger' },
}
const look = (status?: string) => STATUS[status || 'info'] || STATUS.info

// WCAG 2.2 2.4.11 (Focus Not Obscured), technique C43 (https://www.w3.org/WAI/WCAG22/Techniques/css/C43): an error
// toast stays until closed, so while a toast shows the page gets scroll padding (and as much room at its end) the
// height of the toast list, and Tab scrolls the focused control clear of it instead of under it (T-39 focus.spec).
const root = ref<HTMLElement>()
const atStart = ref(false)
let ro: ResizeObserver | undefined
let list: HTMLElement | null | undefined
const toastOpen = () => !!list?.querySelector('[data-toast-status]:not([data-state="closed"]):not([data-limited])')
// Is the inline end edge (where the list sits, about 24rem wide) covered by an open dialog that leaves the start free?
function place() {
  if (!toastOpen()) return void (atStart.value = false)
  const w = window.innerWidth
  const band = Math.min(w, 400)
  const rtl = document.documentElement.dir === 'rtl'
  const open = [...document.querySelectorAll<HTMLElement>('[role=dialog][data-state=open], [role=alertdialog][data-state=open]')]
  const rects = open.map((d) => d.getBoundingClientRect())
  atStart.value =
    rects.some((r) => (rtl ? r.left < band : r.right > w - band)) && rects.every((r) => (rtl ? r.right < w - band : r.left > band))
}
function clearRoom() {
  document.documentElement.style.scrollPaddingBlockEnd = ''
  document.body.style.paddingBlockEnd = ''
}
onMounted(() => {
  list = root.value?.querySelector('ol')
  document.addEventListener('focusin', place, true)
  if (!list || typeof ResizeObserver === 'undefined') return
  ro = new ResizeObserver(() => {
    place()
    const h = toastOpen() ? Math.ceil(list!.getBoundingClientRect().height) : 0
    if (!h) return clearRoom()
    document.documentElement.style.scrollPaddingBlockEnd = `${h}px`
    document.body.style.paddingBlockEnd = `${h}px`
  })
  ro.observe(list)
})
onBeforeUnmount(() => {
  document.removeEventListener('focusin', place, true)
  ro?.disconnect()
  clearRoom()
})
</script>

<template>
  <!-- data-ui-toaster: Reka's announcers (role=alert) render here, so a test can tell them from a page's own alerts. -->
  <div ref="root" class="contents" data-ui-toaster>
    <ToastRoot
      v-for="t in ordered"
      :key="t.id"
      :toast="t"
      :data-toast-status="t.status || 'info'"
      class="pointer-events-auto flex w-full items-start gap-3 rounded-surface border border-line bg-paper-2 py-3 pe-2 ps-4 text-sm text-ink shadow-2 outline-none data-[limited]:hidden data-[state=closed]:hidden motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)] [--ui-enter-from:translateY(8px)]"
    >
      <span class="mt-0.5 size-4 shrink-0" :class="[look(t.status).icon, look(t.status).tone]" aria-hidden="true"></span>
      <div class="min-w-0 flex-1 py-px">
        <ToastTitle class="visually-hidden">{{ look(t.status).label() }}:</ToastTitle>
        <ToastDescription class="break-words" />
      </div>
      <ToastClose as-child>
        <UiButton variant="quiet" size="sm" icon="lucide-x" class="-my-1 text-ink-2" :aria-label="__('Close')" />
      </ToastClose>
    </ToastRoot>
    <ToastViewport
      class="pointer-events-none fixed bottom-0 z-toast m-0 flex w-full list-none flex-col gap-2 p-4 outline-none sm:w-[24rem]"
      :class="atStart ? 'start-0' : 'end-0'"
    />
  </div>
</template>
