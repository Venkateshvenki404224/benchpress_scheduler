<script setup lang="ts">
// Person or team at the top of the host page (owner fe2; plan 40 G-01): round photo, or initials on a quiet ground
// when there is none (never the tenant colour: it marks only the selected item and the one primary action), the
// name as the page's h1, and the bio. Text only, never v-html. The photo address is checked (same-site or
// http/https) before it is used. UiAvatar (Reka Avatar) replaces the photo markup once T-15 has built it.
import { computed, ref } from 'vue'
import { initials, safeUrl } from './guestKit'

const props = withDefaults(defineProps<{ name: string; photo?: string; bio?: string; compact?: boolean }>(), {
  photo: '',
  bio: '',
  compact: false,
})
const src = computed(() => safeUrl(props.photo))
const broken = ref(false)
const size = computed(() => (props.compact ? 'size-10 text-sm' : 'size-16 text-lg'))
</script>

<template>
  <div class="flex items-start gap-4" data-testid="host-header">
    <img
      v-if="src && !broken"
      :src="src"
      alt=""
      class="shrink-0 rounded-full border border-line object-cover"
      :class="size"
      @error="broken = true"
    />
    <span
      v-else
      class="flex shrink-0 items-center justify-center rounded-full bg-sunk font-semibold text-ink-2"
      :class="size"
      aria-hidden="true"
      >{{ initials(name) }}</span
    >
    <div class="min-w-0 flex-1 self-center">
      <h1 class="break-words text-xl font-semibold text-ink">{{ name }}</h1>
      <p v-if="bio" class="mt-1 whitespace-pre-line break-words text-md text-ink-2">{{ bio }}</p>
    </div>
  </div>
</template>
