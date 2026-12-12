<script setup lang="ts">
// /forbidden (S-16, 44-ux-spec.md section 6.14). Names nobody (D-30): "a Scheduler admin in your workspace".
import NoticeCard from './NoticeCard.vue'
</script>

<template>
  <NoticeCard icon="lucide-lock" :title="__('You cannot open this page')" home-testid="forbidden-home" data-testid="forbidden">
    <p>{{ __('Your role does not include this page. Ask a Scheduler admin in your workspace if you need it.') }}</p>
  </NoticeCard>
</template>
