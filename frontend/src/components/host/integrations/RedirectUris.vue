<script setup lang="ts">
// Redirect addresses the System Manager registers with the provider, each in a read-only field with its own Copy
// button. The result shows on the button ("Copied" for 4 s, announced politely); a blocked clipboard selects the
// address and says so (ux spec 44 section 6.18). No toast.
import { ref } from 'vue'
import { __ } from '@/i18n'
import { UiButton, UiInput } from '@/components/ui'
import { copyText } from '@/components/host/eventtype/clipboard'

defineProps<{ uris: string[]; heading: string; help?: string }>()

const copied = ref(-1)
const failed = ref(-1)
let timer: number | undefined

async function copy(uri: string, i: number) {
  window.clearTimeout(timer)
  if (await copyText(uri)) {
    failed.value = -1
    copied.value = i
    timer = window.setTimeout(() => (copied.value = -1), 4000)
    return
  }
  copied.value = -1
  failed.value = i
  const el = document.getElementById('redirect-uri-' + i) as HTMLInputElement | null
  el?.focus()
  el?.select()
}
</script>

<template>
  <section class="grid gap-2" data-testid="redirect-uris">
    <h3 class="text-sm font-semibold text-ink">{{ heading }}</h3>
    <p v-if="help" class="text-sm text-ink-2">{{ help }}</p>
    <ul v-if="uris.length" class="grid gap-2">
      <li v-for="(u, i) in uris" :key="u" class="grid gap-1">
        <div class="flex flex-wrap items-center gap-2">
          <div class="min-w-0 flex-1">
            <UiInput
              :id="'redirect-uri-' + i"
              class="font-mono text-xs"
              :model-value="u"
              readonly
              :label="heading + ' ' + (i + 1)"
              hide-label
              data-testid="redirect-uri"
              @focus="($event.target as HTMLInputElement).select()"
            />
          </div>
          <span aria-live="polite">
            <UiButton
              size="sm"
              :icon="copied === i ? 'lucide-check' : 'lucide-copy'"
              :label="copied === i ? __('Copied') : __('Copy')"
              data-testid="copy-redirect"
              @click="copy(u, i)"
            />
          </span>
        </div>
        <p v-if="failed === i" class="text-sm text-ink-2" role="status">{{ __('Could not copy. Select the address and copy it yourself.') }}</p>
      </li>
    </ul>
    <p v-else class="text-sm text-ink-2" data-testid="redirect-none">{{ __('The server has not listed an address yet.') }}</p>
  </section>
</template>
