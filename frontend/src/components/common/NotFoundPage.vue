<script setup lang="ts">
import NoticeCard from './NoticeCard.vue'
</script>

<template>
  <NoticeCard icon="lucide-search-x" :title="__('Page not found')">
    <span data-testid="not-found">{{ __('This page does not exist, or it moved.') }}</span>
  </NoticeCard>
</template>
