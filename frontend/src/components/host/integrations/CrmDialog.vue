<script setup lang="ts">
// "Zoho CRM" settings in a dialog, opened from the Zoho card's "CRM settings" button (owner, 11 Dec 2026: the Zoho card
// stays short, like the Google card). UiDialog around CrmSettings (UiForm). Saving keeps the dialog open with "Saved"
// beside Save (ux spec 44 section 6.9, no toast); Cancel, Close, Escape or the backdrop close it.
import { UiDialog } from '@/components/ui'
import CrmSettings from './CrmSettings.vue'
import type { CrmSettings as CrmSettingsData } from './state'

defineProps<{ open: boolean; settings?: CrmSettingsData | null; linked: boolean }>()
const emit = defineEmits<{ 'update:open': [boolean]; saved: [CrmSettingsData] }>()
</script>

<template>
  <UiDialog
    :open="open"
    :title="__('Zoho CRM')"
    :description="__('What a booking creates in Zoho CRM.')"
    size="lg"
    data-testid="crm-dialog"
    @update:open="(v: boolean) => emit('update:open', v)"
  >
    <CrmSettings :settings="settings" :linked="linked" @saved="(s: CrmSettingsData) => emit('saved', s)" @cancel="emit('update:open', false)" />
  </UiDialog>
</template>
