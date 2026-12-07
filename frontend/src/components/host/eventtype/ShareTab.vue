<script setup lang="ts">
// Share tab: the booking link and an inline embed snippet, each with a Copy button. The snippet is the one embed.js
// reads (a div with data-benchpress-inline and the script from this site's assets).
import { __ } from '@/i18n'
import { computed } from 'vue'
import { toast } from '@/lib/toast'
import { absoluteUrl, copyText } from './clipboard'
import { embedPath, previewPath, type EventTypeForm } from './model'

const props = defineProps<{ form: EventTypeForm }>()
const link = computed(() => absoluteUrl(props.form.url))
const snippet = computed(
  () =>
    `<div data-benchpress-inline data-url="${absoluteUrl(embedPath(props.form.url))}"></div>\n<script async src="${window.location.origin}/assets/benchpress_scheduler/embed.js"><\/script>`,
)
const embedUrl = computed(() => absoluteUrl(embedPath(props.form.url)))
const scriptTag = computed(() => `<script async src="${window.location.origin}/assets/benchpress_scheduler/embed.js"><\/script>`)
const popupSnippet = computed(
  () => `<button data-benchpress-popup data-url="${embedUrl.value}">${__('Book a time')}</button>\n${scriptTag.value}`,
)
const floatingSnippet = computed(
  () => `<div data-benchpress-floating data-url="${embedUrl.value}" data-label="${__('Book a time')}"></div>\n${scriptTag.value}`,
)
async function copy(text: string, ok: string) {
  if (await copyText(text)) toast.success(ok)
  else toast.error(__('Could not copy. Select the text and copy it yourself.'))
}
</script>

<template>
  <div class="grid gap-6" data-testid="tab-share">
    <section class="grid gap-2" aria-labelledby="et-share-link">
      <h3 id="et-share-link" class="text-sm font-bold text-ink">{{ __('Booking link') }}</h3>
      <div class="flex flex-wrap items-center gap-2">
        <input class="form-input min-w-0 flex-1" readonly :value="link" :aria-label="__('Booking link')" data-testid="share-link" @focus="($event.target as HTMLInputElement).select()" />
        <button type="button" class="btn btn-primary max-lg:min-h-11" data-testid="copy-link" @click="copy(link, __('Link copied'))"><span class="lucide-copy size-4" aria-hidden="true"></span>{{ __('Copy link') }}</button>
        <a :href="previewPath(form.url)" target="_blank" rel="noopener" class="btn btn-outline max-lg:min-h-11" data-testid="share-preview"><span class="lucide-external-link size-4" aria-hidden="true"></span>{{ __('Preview') }}</a>
      </div>
      <p v-if="!form.is_active" class="form-help" role="status">{{ __('This type is off. The link shows \'Page not found\'.') }}</p>
    </section>

    <section class="grid gap-2" aria-labelledby="et-share-embed">
      <h3 id="et-share-embed" class="text-sm font-bold text-ink">{{ __('Embed on your site') }}</h3>
      <p class="text-sm text-ink-muted">{{ __('Paste this where the booking page should appear.') }}</p>
      <textarea class="form-input w-full font-mono text-xs" rows="4" readonly :value="snippet" :aria-label="__('Embed code')" data-testid="share-embed" spellcheck="false" @focus="($event.target as HTMLTextAreaElement).select()"></textarea>
      <div><button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="copy-embed" @click="copy(snippet, __('Code copied'))"><span class="lucide-code size-4" aria-hidden="true"></span>{{ __('Copy code') }}</button></div>
      <p class="form-help" data-testid="share-embed-sites">
        <span class="font-semibold">{{ __('Allowed websites') }}</span> ({{ __('Workspace settings') }}): {{ __('Only these sites may show your booking page inside their own pages. Empty means no other site can.') }}
        {{ __('An admin can change the list.') }}
      </p>
    </section>

    <section class="grid gap-2" aria-labelledby="et-share-popup">
      <h3 id="et-share-popup" class="text-sm font-bold text-ink">{{ __('Popup button') }}</h3>
      <p class="text-sm text-ink-muted">{{ __('A button on your page opens the booking page in an overlay. Esc closes it.') }}</p>
      <textarea class="form-input w-full font-mono text-xs" rows="3" readonly :value="popupSnippet" :aria-label="__('Popup code')" data-testid="share-popup" spellcheck="false" @focus="($event.target as HTMLTextAreaElement).select()"></textarea>
      <div><button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="copy-popup" @click="copy(popupSnippet, __('Code copied'))"><span class="lucide-code size-4" aria-hidden="true"></span>{{ __('Copy code') }}</button></div>
    </section>

    <section class="grid gap-2" aria-labelledby="et-share-floating">
      <h3 id="et-share-floating" class="text-sm font-bold text-ink">{{ __('Floating button') }}</h3>
      <p class="text-sm text-ink-muted">{{ __('A round button stays in the corner of every page and opens the same overlay.') }}</p>
      <textarea class="form-input w-full font-mono text-xs" rows="3" readonly :value="floatingSnippet" :aria-label="__('Floating button code')" data-testid="share-floating" spellcheck="false" @focus="($event.target as HTMLTextAreaElement).select()"></textarea>
      <div><button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="copy-floating" @click="copy(floatingSnippet, __('Code copied'))"><span class="lucide-code size-4" aria-hidden="true"></span>{{ __('Copy code') }}</button></div>
    </section>
  </div>
</template>
