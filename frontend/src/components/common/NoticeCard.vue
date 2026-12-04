<script setup lang="ts">
// Centred notice used by /forbidden and the not-found page: icon tile in the brand tint, title, the sentence,
// "Go to Dashboard" and Log out.
import { useRouter } from 'vue-router'
import { vFocus } from 'frappe-ui'
import UiEmptyState from '@/components/ui/UiEmptyState.vue'
import { logout } from '@/stores/session'

defineProps<{ icon: string; title: string }>()
const router = useRouter()
</script>

<template>
  <UiEmptyState :icon="icon" :title="title">
    <slot />
    <template #actions>
      <button v-focus type="button" class="btn btn-primary" data-testid="go-home" @click="router.push('/')">{{ __('Go to Dashboard') }}</button>
      <button type="button" class="btn btn-link" @click="logout()">{{ __('Log out') }}</button>
    </template>
  </UiEmptyState>
</template>
