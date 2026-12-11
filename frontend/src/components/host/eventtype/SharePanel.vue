<script setup lang="ts">
// The share panel shown at the top of the editor right after Create (44-ux-spec.md sections 5.4 and 6.2; REQ UX-04):
// "{0} is created", one line, the full booking address, then Copy link (the screen's one primary while it shows),
// Preview (a new tab) and Hide. Focus moves to the heading when it appears. After Copy, "Link copied" shows beside the
// buttons for 4 s in a polite status; a blocked clipboard says so there and selects the address. Not a toast, not a
// dialog: a paper-2 panel with a hairline.
import { __ } from '@/i18n'
import { computed, nextTick, onMounted, ref } from 'vue'
import { UiButton } from '@/components/ui'
import { absoluteUrl, useCopy } from './clipboard'
import { previewPath } from './model'

const props = defineProps<{ title: string; url: string }>()
defineEmits<{ hide: [] }>()

const link = computed(() => absoluteUrl(props.url))
// Break the address only after a "/" (section 2.7); the text itself stays the address.
const parts = computed(() => link.value.split(/(?<=\/)/))
const heading = ref<HTMLElement | null>(null)
const linkEl = ref<HTMLElement | null>(null)
const { copied, failed, copy } = useCopy()

onMounted(async () => {
  await nextTick()
  heading.value?.focus()
})
</script>

<template>
  <section class="mb-6 rounded-surface border border-line bg-paper-2 p-5" aria-labelledby="et-share-panel-title" data-testid="share-panel">
    <h2 id="et-share-panel-title" ref="heading" tabindex="-1" class="text-md font-semibold text-ink focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">
      {{ __('{0} is created', [title]) }}
    </h2>
    <p class="mt-1 text-sm text-ink-2">{{ __('Share this link. People book on it without signing in.') }}</p>
    <p ref="linkEl" class="mt-3 text-sm font-medium text-ink" data-testid="share-panel-link"><template v-for="(p, i) in parts" :key="i">{{ p }}<wbr /></template></p>
    <div class="mt-4 flex flex-wrap items-center gap-2">
      <UiButton variant="primary" icon="lucide-copy" :label="__('Copy link')" data-testid="share-copy" @click="copy(link, linkEl)" />
      <UiButton variant="secondary" icon="lucide-external-link" :href="previewPath(url)" target="_blank" rel="noopener" :label="__('Preview')" data-testid="share-panel-preview" />
      <UiButton variant="quiet" :label="__('Hide')" data-testid="share-panel-hide" @click="$emit('hide')" />
      <p role="status" class="flex items-center gap-1.5 text-sm" :class="failed ? 'text-danger' : 'text-ink-2'" data-testid="share-copied">
        <template v-if="copied"><span class="lucide-check size-4 text-ok" aria-hidden="true"></span>{{ __('Link copied') }}</template>
        <template v-else-if="failed">{{ __('Could not copy. Select the link and copy it yourself.') }}</template>
      </p>
    </div>
  </section>
</template>
