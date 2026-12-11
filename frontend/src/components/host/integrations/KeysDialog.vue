<script setup lang="ts">
// The key dialog of a workspace Google or Zoho card (ux spec 44 section 6.9; plan 40 D-06): UiDialog around the
// ClientForm (UiForm). System Managers only; the description says who enters the keys (ADM-06, section 3.6) and names
// nobody (D-30). Saving closes the dialog and hands the new card to the page. The provider's note (not yet verified
// live: ZOHO_NOTE, or the card's `notes` for Google) sits at the top of the dialog, not on the card (owner, 11 Dec 2026: the card stays short).
import { computed } from 'vue'
import { __ } from '@/i18n'
import { UiDialog } from '@/components/ui'
import ClientForm from './ClientForm.vue'
import { KEYS_DIALOG_NOTE, ZOHO_NOTE, type Card } from './state'

const props = defineProps<{ open: boolean; card: Card | null }>()
const emit = defineEmits<{ 'update:open': [boolean]; saved: [Card] }>()
const note = computed(() => (props.card?.provider === 'zoho' ? __(ZOHO_NOTE) : props.card?.notes || ''))
const title = computed(() => (props.card?.provider === 'zoho' ? __('Zoho keys') : __('Google keys')))

function onSaved(card: Card) {
  emit('saved', card)
  emit('update:open', false)
}
</script>

<template>
  <UiDialog
    :open="open && !!card"
    :title="title"
    :description="__(KEYS_DIALOG_NOTE)"
    size="lg"
    :data-testid="card ? 'keys-dialog-' + card.provider : undefined"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <p v-if="note" class="mb-5 rounded-surface bg-warn-soft p-3 text-sm text-ink" :data-testid="card?.provider === 'zoho' ? 'zoho-note' : 'keys-note'">
      <span class="lucide-triangle-alert me-1.5 inline-block size-4 align-[-3px] text-warn" aria-hidden="true"></span>{{ note }}
    </p>
    <ClientForm v-if="card" :key="card.provider" :card="card" @saved="onSaved" @cancel="emit('update:open', false)" />
  </UiDialog>
</template>
