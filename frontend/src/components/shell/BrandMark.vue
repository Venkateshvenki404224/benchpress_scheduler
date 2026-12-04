<script setup lang="ts">
// The tenant's square mark (layout.md §2): branding.favicon (there is no `mark` key, CR-1); without one, the
// organisation's initials on the brand fill. Decorative: the name is always written next to it or in a label.
import { computed } from 'vue'
import { markInitials, markUrl } from '@/stores/branding'

withDefaults(defineProps<{ size?: string }>(), { size: 'size-8' })
const url = computed(() => markUrl())
</script>

<template>
  <img v-if="url" :src="url" alt="" class="shrink-0 rounded-md object-contain" :class="size" />
  <span
    v-else
    class="flex shrink-0 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-fg"
    :class="size"
    aria-hidden="true"
    >{{ markInitials() }}</span
  >
</template>
