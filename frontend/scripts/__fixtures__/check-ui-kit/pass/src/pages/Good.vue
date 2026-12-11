<script setup lang="ts">
import { UiThing } from '@/components/ui'
</script>

<template>
  <section>
    <UiThing variant="primary" />
    <UiButton variant="secondary" :label="__('Save')" @click="save" />
    <UiButton :variant="busy ? 'quiet' : 'primary'" :label="__('Next')" />
    <UiDialog role="alertdialog" :title="__('Remove')" />
    <div role="status" tabindex="-1">{{ __('Saved') }}</div>
    <form @submit.prevent="save"><UiThing /></form>
  </section>
</template>
