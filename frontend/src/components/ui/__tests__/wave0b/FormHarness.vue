<script setup lang="ts">
// Test fixture for the wave 0b vitests: a form of 2 fields, or 4 with `many` (so the summary shows).
import { reactive } from 'vue'
import UiForm from '../../UiForm.vue'
import UiInput from '../../UiInput.vue'
import UiTextarea from '../../UiTextarea.vue'

defineProps<{ many?: boolean; serverError?: unknown; errors?: Record<string, string> | null }>()
const emit = defineEmits<{ saved: [values: Record<string, string>]; invalid: [fields: unknown] }>()
const f = reactive({ title: '', slug: '', email: '', notes: '' })
const atLeast3 = (v: unknown) => (String(v ?? '').length < 3 ? 'Use at least 3 letters.' : undefined)
defineExpose({ f })
</script>

<template>
  <UiForm
    data-testid="tf"
    :server-error="serverError"
    :errors="errors"
    @submit="emit('saved', { ...f })"
    @invalid="emit('invalid', $event)"
  >
    <UiInput
      v-model="f.title"
      name="title"
      label="Title"
      required
      required-message="Enter a title."
      :validate="atLeast3"
      maxlength="140"
      data-testid="t-title"
    />
    <UiInput v-model="f.slug" name="slug" label="Link name" help="Used in the link." data-testid="t-slug" />
    <template v-if="many">
      <UiInput v-model="f.email" name="email" type="email" label="Email" data-testid="t-email" />
      <UiTextarea v-model="f.notes" name="notes" label="Notes" optional data-testid="t-notes" />
    </template>
  </UiForm>
</template>
