<script setup lang="ts">
// Offline banner (design/shell.md §3; R-05 Vristo alert look). State: stores/ui.ts; failures are counted in net.ts.
// Sticky under the 56 px header.
import UiButton from '@/components/ui/UiButton.vue'
import { connection, ping } from '@/stores/ui'
</script>

<template>
  <div role="status" aria-live="polite" class="sticky top-[56px] z-bc-banner">
    <div
      v-if="connection.offline"
      class="flex min-h-bc-banner flex-wrap items-center gap-x-3 gap-y-1 border-b border-bc-warning-line bg-bc-warning-bg px-4 py-1.5 text-sm text-bc-warning-ink sm:px-6"
      data-testid="offline-banner"
    >
      <span class="lucide-wifi-off size-4 shrink-0" aria-hidden="true"></span>
      <span class="flex-1">
        <strong class="font-bold">{{ __('You are offline.') }}</strong>
        {{ __('What you typed stays on this screen. Nothing is saved until you see a confirmation.') }}
        <span class="tabular-nums">{{ connection.checking ? __('Checking now…') : __('Checking again in {0} s.', [connection.retryIn]) }}</span>
      </span>
      <UiButton variant="outline" size="sm" :label="__('Try now')" :loading="connection.checking" @click="ping()" />
    </div>
    <div
      v-else-if="connection.backOnline"
      class="flex min-h-bc-banner items-center gap-3 border-b border-bc-success-line bg-bc-success-bg px-4 text-sm text-bc-success-ink sm:px-6"
      data-testid="online-banner"
    >
      <span class="lucide-wifi size-4 shrink-0" aria-hidden="true"></span>
      <strong class="font-bold">{{ __('Back online.') }}</strong>
    </div>
  </div>
</template>
