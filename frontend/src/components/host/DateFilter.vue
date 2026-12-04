<script setup lang="ts">
// One date filter: a button that opens a reka-ui popover with a calendar. Value is 'YYYY-MM-DD' or ''.
import { ref } from 'vue'
import { UiCalendar, UiPopover } from '@/components/ui'

const props = defineProps<{ modelValue: string; label: string }>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()
const open = ref(false)
function pick(v: string | null) {
  emit('update:modelValue', v || '')
  open.value = false
}
void props
</script>

<template>
  <div>
    <span class="form-label">{{ label }}</span>
    <div class="flex">
      <UiPopover v-model:open="open">
        <template #trigger>
          <button type="button" class="form-input flex min-h-10 w-40 items-center gap-2 text-left" :data-testid="'date-' + label">
            <span class="lucide-calendar size-4 shrink-0 text-ink-faint" aria-hidden="true"></span>
            <span :class="modelValue ? 'text-ink' : 'text-ink-faint'">{{ modelValue || __('Any date') }}</span>
          </button>
        </template>
        <UiCalendar :model-value="modelValue || null" :aria-label="label" @update:model-value="pick" />
      </UiPopover>
      <button v-if="modelValue" type="button" class="btn btn-ghost btn-sm ml-1" :aria-label="__('Clear date')" @click="emit('update:modelValue', '')">
        <span class="lucide-x size-4" aria-hidden="true"></span>
      </button>
    </div>
  </div>
</template>
