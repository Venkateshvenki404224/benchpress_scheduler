<script setup lang="ts">
// Catch-all of the booking routes: our own Page not found state (never Frappe's 404, no link to the host app).
import GuestShell from '@/components/guest/GuestShell.vue'
import StateScreens from '@/components/guest/StateScreens.vue'
</script>

<template>
  <GuestShell>
    <StateScreens kind="notfound" />
  </GuestShell>
</template>
