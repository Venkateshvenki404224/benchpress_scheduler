<script setup lang="ts">
// Vristo notification look on vue-sonner (components.md §2): surface panel, 6 px radius, raised shadow,
// semibold 14 px, coloured leading icon, bottom right, 3 visible. Mount it ONCE, before the app content
// (App.vue): vue-sonner's Toaster only shows toasts published after it subscribed.
import { Toaster } from 'vue-sonner'

const classes = {
  toast: 'toast group w-[360px] max-w-[calc(100vw-2rem)] items-center text-ink',
  title: 'text-sm font-semibold text-ink',
  description: 'text-sm font-normal text-ink-muted',
  icon: 'mr-1 shrink-0 [&_svg]:size-4',
  closeButton:
    'order-1 ml-auto grid size-6 shrink-0 place-items-center rounded text-ink-faint hover:bg-subtle hover:text-ink [&_svg]:size-4',
  actionButton: 'btn btn-sm btn-outline ml-auto',
  cancelButton: 'btn btn-sm btn-ghost',
  success: '[&_[data-icon]]:text-bc-success-dot',
  error: '[&_[data-icon]]:text-bc-danger-dot',
  warning: '[&_[data-icon]]:text-bc-warning-dot',
  info: '[&_[data-icon]]:text-bc-info-dot',
}
</script>

<template>
  <Toaster
    position="bottom-right"
    :close-button="true"
    :expand="false"
    :rich-colors="false"
    :visible-toasts="3"
    :toast-options="{ unstyled: true, classes }"
  />
</template>
