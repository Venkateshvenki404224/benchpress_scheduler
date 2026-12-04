<script setup lang="ts">
// Shared loading / empty / error patterns (design/shell.md §5; R-05 BP skeleton_rows / empty_state / error_state).
//   <StateMessage state="loading" :rows="5" />
//   <StateMessage state="empty" message="No one is waiting." />
//   <StateMessage state="error" :error="queue.error" @retry="queue.reload()" />
import { computed } from 'vue'
import UiSkeleton from '@/components/ui/UiSkeleton.vue'
import { errorMessage } from '@/lib/errors'

const props = withDefaults(
  defineProps<{ state: 'loading' | 'empty' | 'error'; message?: string; error?: unknown; rows?: number }>(),
  { rows: 3 },
)
defineEmits<{ retry: [] }>()

const text = computed(() => props.message || (props.state === 'error' ? errorMessage(props.error) : ''))
</script>

<template>
  <!-- Skeleton appears only after 300 ms, so fast loads do not flash. -->
  <UiSkeleton v-if="state === 'loading'" :rows="rows" />
  <div v-else-if="state === 'empty'" class="py-6 text-sm text-ink-muted">
    {{ text }}
    <slot />
  </div>
  <div
    v-else
    role="alert"
    class="flex items-start gap-3 rounded-md border border-bc-danger-line bg-bc-danger-bg p-4 text-sm text-bc-danger-ink"
  >
    <span class="lucide-circle-x mt-0.5 size-4 shrink-0" aria-hidden="true"></span>
    <span class="flex-1 font-semibold">{{ text }}</span>
    <button type="button" class="btn btn-outline-danger btn-sm" @click="$emit('retry')">{{ __('Try again') }}</button>
  </div>
</template>
