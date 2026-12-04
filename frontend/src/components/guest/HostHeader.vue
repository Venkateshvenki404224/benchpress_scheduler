<script setup lang="ts">
// Person or team at the top of the host page: round photo (initials on the brand tint when none), name, bio.
// Text only: never v-html. The photo address is checked (same-site or http/https) before it is used.
import { computed, ref } from 'vue'
import { initials, safeUrl } from './guestKit'

const props = withDefaults(defineProps<{ name: string; photo?: string; bio?: string; compact?: boolean }>(), {
  photo: '',
  bio: '',
  compact: false,
})
const src = computed(() => safeUrl(props.photo))
const broken = ref(false)
</script>

<template>
  <div class="flex items-center gap-4" :class="compact ? '' : 'sm:gap-5'" data-testid="host-header">
    <img
      v-if="src && !broken"
      :src="src"
      alt=""
      class="shrink-0 rounded-full object-cover"
      :class="compact ? 'size-14' : 'size-14 sm:size-[72px]'"
      @error="broken = true"
    />
    <span
      v-else
      class="flex shrink-0 items-center justify-center rounded-full bg-primary-light text-lg font-bold text-primary-strong"
      :class="compact ? 'size-14' : 'size-14 sm:size-[72px] sm:text-xl'"
      aria-hidden="true"
      >{{ initials(name) }}</span
    >
    <div class="min-w-0">
      <h1 class="break-words text-bc-heading text-ink sm:text-bc-display">{{ name }}</h1>
      <p v-if="bio" class="mt-1 whitespace-pre-line break-words text-sm text-ink-muted">{{ bio }}</p>
    </div>
  </div>
</template>
