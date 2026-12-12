<script setup lang="ts">
// AuthAlert: the one page-level message of a sign-in form, above its button (docs/login-override §3). The element
// stays in the page with role="alert", so a new message is announced; it is hidden while there is none.
defineProps<{ text?: string }>()
</script>

<template>
  <p
    role="alert"
    class="items-start gap-3 rounded-control bg-danger-soft px-4 py-3 text-sm text-ink before:mt-1.5 before:size-2 before:shrink-0 before:rounded-full before:bg-danger before:content-['']"
    :class="text ? 'flex' : 'hidden'"
  >
    {{ text }}
  </p>
</template>
