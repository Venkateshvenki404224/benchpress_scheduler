<script setup lang="ts">
// The tenant's square mark (44-ux-spec.md section 2.1): branding.favicon (the record has no `mark` key); a workspace
// with nothing of its own shows the product icon; otherwise the organisation's initials on the tenant colour.
// Decorative: the name is always written next to it or in a label.
import { computed } from 'vue'
import { markInitials, markUrl } from '@/stores/branding'

withDefaults(defineProps<{ size?: 'size-7' | 'size-8' }>(), { size: 'size-8' })
const url = computed(() => markUrl())
</script>

<template>
  <img v-if="url" :src="url" alt="" class="shrink-0 rounded-control object-contain" :class="size" data-testid="brand-mark" />
  <span
    v-else
    class="flex shrink-0 select-none items-center justify-center rounded-control bg-accent text-xs font-semibold text-accent-ink"
    :class="size"
    aria-hidden="true"
    data-testid="brand-mark"
    >{{ markInitials() }}</span
  >
</template>
