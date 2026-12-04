<script setup lang="ts">
// Redirect addresses the admin registers with the provider, each with a Copy button.
import { toast } from '@/lib/toast'
import { __ } from '@/i18n'
import { copyText } from '@/components/host/eventtype/clipboard'

defineProps<{ uris: string[]; heading: string; help?: string }>()

async function copy(uri: string) {
  if (await copyText(uri)) toast.success(__('Address copied'))
  else toast.error(__('Could not copy. Select the address and copy it yourself.'))
}
</script>

<template>
  <section class="grid gap-2" data-testid="redirect-uris">
    <h4 class="text-sm font-bold text-ink">{{ heading }}</h4>
    <p v-if="help" class="text-xs text-ink-muted">{{ help }}</p>
    <ul v-if="uris.length" class="grid gap-2">
      <li v-for="(u, i) in uris" :key="u" class="flex flex-wrap items-center gap-2">
        <input class="form-input min-w-0 flex-1 font-mono text-xs" readonly :value="u" :aria-label="heading + ' ' + (i + 1)" data-testid="redirect-uri" @focus="($event.target as HTMLInputElement).select()" />
        <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" data-testid="copy-redirect" @click="copy(u)">
          <span class="lucide-copy size-4" aria-hidden="true"></span>{{ __('Copy') }}
        </button>
      </li>
    </ul>
    <p v-else class="text-xs text-ink-muted" data-testid="redirect-none">{{ __('The server has not listed an address yet.') }}</p>
  </section>
</template>
