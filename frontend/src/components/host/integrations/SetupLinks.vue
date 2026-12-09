<script setup lang="ts">
// Setup links on the Google and Zoho key forms (Benchpress staff only, like the form itself): the provider console
// pages where the OAuth client is made, and the setup guide in this repository (docs/INTEGRATIONS.md, sections 2
// and 3). The Zoho console follows the data centre chosen in the form. Links open in a new tab.
import { computed } from 'vue'
import { __ } from '@/i18n'

const props = defineProps<{ provider: string; dc?: string }>()

const GUIDE = 'https://github.com/Venkateshvenki404224/benchpress_scheduler/blob/main/docs/INTEGRATIONS.md'
const ZOHO_CONSOLE: Record<string, string> = {
  com: 'https://api-console.zoho.com',
  in: 'https://api-console.zoho.in',
  eu: 'https://api-console.zoho.eu',
}

const links = computed(() =>
  props.provider === 'google'
    ? [
        { key: 'google-apis', label: __('Turn on Calendar and Gmail APIs'), href: 'https://console.cloud.google.com/apis/library' },
        { key: 'google-consent', label: __('OAuth consent screen'), href: 'https://console.cloud.google.com/apis/credentials/consent' },
        { key: 'google-credentials', label: __('Create the OAuth client'), href: 'https://console.cloud.google.com/apis/credentials' },
        { key: 'guide', label: __('Setup guide'), href: GUIDE + '#2-google-client' },
      ]
    : [
        { key: 'zoho-console', label: __('Open Zoho API Console'), href: ZOHO_CONSOLE[props.dc || 'com'] || ZOHO_CONSOLE.com },
        { key: 'guide', label: __('Setup guide'), href: GUIDE + '#3-zoho-client' },
      ],
)
</script>

<template>
  <nav class="flex flex-wrap gap-x-4 gap-y-1 text-xs" :aria-label="__('Setup links')" :data-testid="'setup-links-' + provider">
    <a
      v-for="l in links"
      :key="l.key"
      :href="l.href"
      target="_blank"
      rel="noopener noreferrer"
      class="inline-flex items-center gap-1 font-semibold text-primary-strong underline-offset-2 hover:underline focus-visible:shadow-bc-focus focus-visible:outline-none"
      :data-testid="'setup-link-' + l.key"
    >
      {{ l.label }}<span class="lucide-external-link size-3" aria-hidden="true"></span>
    </a>
  </nav>
</template>
