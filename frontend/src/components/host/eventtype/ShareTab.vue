<script setup lang="ts">
// Share tab (44-ux-spec.md section 6.2): the booking link with Copy link and Preview, then three ways to put the
// booking page on a website (inline, popup button, floating button), each a read-only code block with Copy code.
// The snippets are the ones public/embed.js reads; they do not change (plan 40 §8.2 rule 5). Every Copy shows its
// own result on the button for 4 s; a blocked clipboard selects the text and says so (section 6.18). No toast.
import { settingsTo } from '@/lib/settingsLink'
import { __ } from '@/i18n'
import { computed, ref } from 'vue'
import { UiButton, UiInput, UiLink, UiTextarea } from '@/components/ui'
import { session } from '@/stores/session'
import { absoluteUrl, useCopy } from './clipboard'
import { embedPath, previewPath, type EventTypeForm } from './model'

const props = defineProps<{ form: EventTypeForm }>()
const link = computed(() => absoluteUrl(props.form.url))
const embedUrl = computed(() => absoluteUrl(embedPath(props.form.url)))
const scriptTag = computed(() => `<script async src="${window.location.origin}/assets/benchpress_scheduler/embed.js"><\/script>`)
const snippet = computed(() => `<div data-benchpress-inline data-url="${embedUrl.value}"></div>\n${scriptTag.value}`)
const popupSnippet = computed(() => `<button data-benchpress-popup data-url="${embedUrl.value}">${__('Book a time')}</button>\n${scriptTag.value}`)
const floatingSnippet = computed(() => `<div data-benchpress-floating data-url="${embedUrl.value}" data-label="${__('Book a time')}"></div>\n${scriptTag.value}`)

const blocks = computed(() => [
  { id: 'embed', title: __('Embed code'), help: __('Paste this where the booking page should appear.'), code: snippet.value, rows: 3, label: __('Embed code') },
  { id: 'popup', title: __('Popup button'), help: __('A button on your page opens the booking page in an overlay. Esc closes it.'), code: popupSnippet.value, rows: 3, label: __('Popup code') },
  {
    id: 'floating',
    title: __('Floating button'),
    help: __('A round button stays in the corner of every page and opens the same overlay.'),
    code: floatingSnippet.value,
    rows: 3,
    label: __('Floating button code'),
  },
])

const linkCopy = useCopy()
const codeCopy = { embed: useCopy(), popup: useCopy(), floating: useCopy() } as Record<string, ReturnType<typeof useCopy>>
const root = ref<HTMLElement | null>(null)
const field = (testid: string) => root.value?.querySelector<HTMLElement>(`[data-testid="${testid}"]`) || null
</script>

<template>
  <div ref="root" class="flex flex-col gap-8" data-testid="tab-share">
    <section class="flex flex-col gap-2" aria-labelledby="et-share-link">
      <h3 id="et-share-link" class="text-md font-semibold text-ink">{{ __('Booking link') }}</h3>
      <div class="flex flex-wrap items-end gap-2">
        <UiInput :model-value="link" readonly :label="__('Booking link')" hide-label class="min-w-0 flex-[1_1_18rem]" data-testid="share-link" @focus="($event.target as HTMLInputElement).select()" />
        <UiButton
          variant="secondary"
          :icon="linkCopy.copied.value ? 'lucide-check' : 'lucide-copy'"
          data-testid="copy-link"
          @click="linkCopy.copy(link, field('share-link'))"
        >
          <span aria-live="polite">{{ linkCopy.copied.value ? __('Link copied') : __('Copy link') }}</span>
        </UiButton>
        <UiButton variant="secondary" icon="lucide-external-link" :href="previewPath(form.url)" target="_blank" rel="noopener" :label="__('Preview')" data-testid="share-preview" />
      </div>
      <p v-if="linkCopy.failed.value" class="text-sm text-danger" role="status">{{ __('Could not copy. Select the text and copy it yourself.') }}</p>
      <p v-if="!form.is_active" class="text-sm text-ink-2" role="status">{{ __('This type is off. Its link shows Page not found until you switch it on.') }}</p>
    </section>

    <section class="flex flex-col gap-6 border-t border-line pt-6" aria-labelledby="et-share-embed">
      <h3 id="et-share-embed" class="text-md font-semibold text-ink">{{ __('Embed on your site') }}</h3>
      <div v-for="b in blocks" :key="b.id" class="flex flex-col gap-2">
        <h4 class="text-sm font-medium text-ink">{{ b.title }}</h4>
        <UiTextarea
          :model-value="b.code"
          readonly
          :rows="b.rows"
          :label="b.label"
          hide-label
          :help="b.help"
          class="font-mono text-xs"
          spellcheck="false"
          :data-testid="'share-' + b.id"
          @focus="($event.target as HTMLTextAreaElement).select()"
        />
        <div class="flex flex-wrap items-center gap-2">
          <UiButton
            variant="secondary"
            size="sm"
            :icon="codeCopy[b.id].copied.value ? 'lucide-check' : 'lucide-code'"
            :data-testid="'copy-' + b.id"
            @click="codeCopy[b.id].copy(b.code, field('share-' + b.id))"
          >
            <span aria-live="polite">{{ codeCopy[b.id].copied.value ? __('Code copied') : __('Copy code') }}</span>
          </UiButton>
          <p v-if="codeCopy[b.id].failed.value" class="text-sm text-danger" role="status">{{ __('Could not copy. Select the text and copy it yourself.') }}</p>
        </div>
      </div>
      <p class="text-sm text-ink-2" data-testid="share-embed-sites">
        <span class="font-medium text-ink">{{ __('Allowed websites') }}</span>:
        {{ __('Only these sites may show your booking page inside their own pages. Empty means no other site can.') }}
        <UiLink v-if="session.isAdmin" :to="settingsTo('workspace')">{{ __('Workspace settings') }}</UiLink>
        <template v-else>{{ __('A Scheduler admin in your workspace can change the list.') }}</template>
      </p>
    </section>
  </div>
</template>
