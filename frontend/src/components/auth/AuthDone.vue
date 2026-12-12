<script setup lang="ts">
// AuthDone: the calm "it worked" state of a sign-in view (sent, created, signed in): a check mark and one sentence.
// It takes focus when it appears (focus()), so the change is read out where the form was.
import { ref } from 'vue'

defineProps<{ text: string }>()
const el = ref<HTMLElement | null>(null)
defineExpose({ focus: () => el.value?.focus() })
</script>

<template>
  <div ref="el" tabindex="-1" class="mt-10 grid justify-items-start gap-4 outline-none" data-testid="auth-done">
    <span class="grid size-12 place-items-center rounded-full bg-ok-soft text-ok" aria-hidden="true">
      <span class="lucide-check size-6"></span>
    </span>
    <p class="text-md text-ink">{{ text }}</p>
  </div>
</template>
