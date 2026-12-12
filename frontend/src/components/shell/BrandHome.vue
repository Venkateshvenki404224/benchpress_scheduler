<script setup lang="ts">
// The head of the sidebar and of the navigation drawer (44-ux-spec.md section 2.1): the tenant mark and short name,
// one link to the dashboard named "{0} home". White label: both come from the Branding record.
import { orgName, shortName } from '@/stores/branding'
import { UiLink } from '@/components/ui'
import BrandMark from './BrandMark.vue'
</script>

<template>
  <UiLink
    to="/"
    plain
    tone="ink"
    class="flex min-h-9 min-w-0 items-center gap-3 rounded-control"
    :aria-label="__('{0} home', [orgName()])"
    data-testid="brand-home"
  >
    <BrandMark size="size-8" />
    <span class="min-w-0 truncate text-md font-semibold text-ink" data-testid="brand-name">{{ shortName() }}</span>
  </UiLink>
</template>
