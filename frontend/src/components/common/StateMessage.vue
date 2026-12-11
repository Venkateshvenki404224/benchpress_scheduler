<script setup lang="ts">
// Loading, empty and error for a block inside a screen (plan 40 section 4.3), as a thin use of UiDataState. Kept API:
//   <StateMessage state="loading" :rows="5" />
//   <StateMessage state="empty" message="No one is waiting." />
//   <StateMessage state="error" :error="queue.error" @retry="queue.reload()" />
// UiDataState does the state switch, aria-busy and the loading delay: nothing for the first 300 ms, then skeleton
// rows. Empty is one quiet line. Error says what broke (lib/errors) with "Try again". Attributes (data-testid) land on
// UiDataState's root.
import { computed } from 'vue'
import { UiButton, UiDataState } from '@/components/ui'
import { errorMessage } from '@/lib/errors'

const props = withDefaults(
  defineProps<{ state: 'loading' | 'empty' | 'error'; message?: string; error?: unknown; rows?: number }>(),
  { rows: 3, message: undefined, error: undefined },
)
const emit = defineEmits<{ retry: [] }>()

const text = computed(() => props.message || (props.state === 'error' ? errorMessage(props.error) : ''))
</script>

<template>
  <UiDataState :state="state" :rows="rows" :delay="300" :error="error" @retry="emit('retry')">
    <template #empty>
      <div class="py-6 text-sm text-ink-2">
        {{ text }}
        <slot />
      </div>
    </template>
    <template #error>
      <div role="alert" class="flex flex-wrap items-start gap-3 rounded-surface border border-line bg-danger-soft p-4 text-sm text-ink">
        <span class="lucide-circle-x mt-0.5 size-4 shrink-0 text-danger" aria-hidden="true"></span>
        <p class="min-w-0 flex-[1_1_12rem] font-medium">{{ text }}</p>
        <UiButton variant="secondary" size="sm" :label="__('Try again')" @click="emit('retry')" />
      </div>
    </template>
  </UiDataState>
</template>
