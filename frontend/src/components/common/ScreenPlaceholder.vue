<script setup lang="ts">
// Temporary body for a screen whose ticket has not landed yet. Replace the page, not this.
import PageHeader from './PageHeader.vue'
defineProps<{ title: string; ticket: string; subtitle?: string }>()
</script>

<template>
  <PageHeader :title="title" :subtitle="subtitle">
    <div class="panel p-5 text-sm text-ink-muted" data-testid="placeholder">{{ __('This screen is being built ({0}).', [ticket]) }}</div>
  </PageHeader>
</template>
