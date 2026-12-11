<script setup lang="ts">
// The webhook list in a dialog, opened from the Webhooks card (owner, 11 Dec 2026: every workspace card stays short and
// the cards line up). UiDialog around WebhooksPanel: add, edit, Send test, Rotate secret and Delete work as before, and
// their own dialogs open on top of this one. The panel's counts go to the page, so the card's badge follows.
import { UiDialog } from '@/components/ui'
import WebhooksPanel from './WebhooksPanel.vue'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean]; count: [number]; paused: [number] }>()
</script>

<template>
  <UiDialog
    :open="open"
    :title="__('Webhooks')"
    :description="__('Signed requests go to these addresses for every booking, reschedule and cancel.')"
    size="lg"
    data-testid="webhooks-dialog"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <WebhooksPanel @count="(n: number) => emit('count', n)" @paused="(n: number) => emit('paused', n)" />
  </UiDialog>
</template>
