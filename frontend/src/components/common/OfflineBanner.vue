<script setup lang="ts">
// Offline banner of the host app (44-ux-spec.md section 2.1). State: stores/ui.ts (net.ts counts failures; a ping every
// 10 s ends the offline state). It sits in the page flow under the header, full width of the content column, never
// fixed or sticky, so it can never cover a focused control. When the link returns, "You are back online." shows for
// 4 s. The words are in a polite live region; the icon is decorative and the state is said in words.
import { connection } from '@/stores/ui'
</script>

<template>
  <div role="status" aria-live="polite">
    <div
      v-if="connection.offline"
      class="flex items-start gap-3 border-b border-line bg-warn-soft px-4 py-2.5 text-sm text-ink md:px-6 lg:px-8"
      data-testid="offline-banner"
    >
      <span class="lucide-wifi-off mt-0.5 size-4 shrink-0 text-warn" aria-hidden="true"></span>
      <p>
        <strong class="font-semibold">{{ __('You are offline.') }}</strong>
        {{ __('Pages you opened stay readable; saving works again when you are back online.') }}
      </p>
    </div>
    <div
      v-else-if="connection.backOnline"
      class="flex items-center gap-3 border-b border-line bg-ok-soft px-4 py-2.5 text-sm text-ink md:px-6 lg:px-8"
      data-testid="online-banner"
    >
      <span class="lucide-wifi size-4 shrink-0 text-ok" aria-hidden="true"></span>
      <p class="font-semibold">{{ __('You are back online.') }}</p>
    </div>
  </div>
</template>
