<script setup lang="ts">
// Any unknown host route (S-16, 44-ux-spec.md section 6.15).
import NoticeCard from './NoticeCard.vue'
</script>

<template>
  <NoticeCard icon="lucide-search-x" :title="__('Page not found')" home-testid="not-found-home" data-testid="not-found">
    <p>{{ __('This page does not exist, or its address changed. Check the address, or start from your dashboard.') }}</p>
  </NoticeCard>
</template>
