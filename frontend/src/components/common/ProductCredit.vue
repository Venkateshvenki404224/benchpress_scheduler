<script setup lang="ts">
// "Powered by Benchpress Scheduler", linked to the product site (lib/product.ts; owner, 12 Dec 2026). Always shown on
// the booking pages and embeds, the sign-in pages and inside the app; quiet, so the workspace's own brand leads.
import { UiLink } from '@/components/ui'
import { __ } from '@/i18n'
import { PRODUCT_NAME, PRODUCT_URL } from '@/lib/product'
</script>

<template>
  <span data-testid="powered-by">
    {{ __('Powered by') }}
    <UiLink :href="PRODUCT_URL" external tone="muted" data-testid="powered-by-link">{{ PRODUCT_NAME }}</UiLink>
  </span>
</template>
