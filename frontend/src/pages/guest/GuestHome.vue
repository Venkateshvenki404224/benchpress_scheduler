<script setup lang="ts">
// Catch-all of the booking routes (owner fe2; plan 40 G-02): our own "Page not found" state, never Frappe's 404,
// and no link to the host app. There is no button: this page cannot know where the visitor meant to go, so the
// words say what to do (check the address, or ask the person who sent it).
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
</script>

<template>
  <GuestShell noindex>
    <StateScreens kind="notfound" page />
  </GuestShell>
</template>
