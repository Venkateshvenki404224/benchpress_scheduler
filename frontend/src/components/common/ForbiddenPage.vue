<script setup lang="ts">
import NoticeCard from './NoticeCard.vue'
</script>

<template>
  <NoticeCard icon="lucide-lock" :title="__('Not allowed')">
    <span data-testid="forbidden">{{ __('Your role cannot open this screen. Ask a workspace admin if you need access.') }}</span>
  </NoticeCard>
</template>
