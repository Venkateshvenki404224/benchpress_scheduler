<script setup lang="ts">
// #0F766E in a comment is fine; so is a /regex/ with a # in it.
const hexOnly = /^#[0-9a-f]{6}$/i
const url = 'https://example.com/a/b' // not a comment start inside a string
const ratio = 3 / 2 / 1
defineExpose({ hexOnly, url, ratio })
</script>

<template>
  <!-- bg-teal-700 in an HTML comment is not a class -->
  <section class="bg-paper text-ink-2 text-sm/6 border-edge w-1/2 rounded-surface" :class="{ 'bg-accent-soft': on }">
    <template #actions><span class="tabular-nums">{{ __('Times') }}</span></template>
  </section>
</template>

<style scoped>
section { color: var(--color-ink); }
</style>
