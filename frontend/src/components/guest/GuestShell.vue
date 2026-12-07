<script setup lang="ts">
// Frame of every public page (owner fe2). Normal view: brand header, content, optional footer. Embed view
// (/book/e/...): no header or footer chrome, transparent, and the height goes to the parent page as
// {type:'benchpress:resize', height} on load and on every size change (embed.js checks origin and source).
// Offline: a banner keeps the visitor informed; the page below stays usable.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { logoUrl, markInitials, markUrl, orgName } from '@/stores/branding'
import { connection } from '@/stores/ui'
import { postToParent } from '@/lib/parent'
import { safeUrl, useIsEmbed, useNoindex } from './guestKit'

const props = withDefaults(defineProps<{ noindex?: boolean; wide?: boolean }>(), { noindex: false, wide: false })

const embed = useIsEmbed()
// The embed is never for search engines; secret event types, confirmation and manage pages pass noindex.
useNoindex(() => embed || props.noindex)

const root = ref<HTMLElement | null>(null)
const logo = computed(() => safeUrl(logoUrl()))
const mark = computed(() => safeUrl(markUrl()))
const privacy = computed(() => safeUrl(boot.privacy_url))
const showPowered = computed(() => boot.show_powered_by === true)

let observer: ResizeObserver | null = null
let mutations: MutationObserver | null = null
let last = 0
const main = ref<HTMLElement | null>(null)
let sizer: ResizeObserver | null = null
function sizeClasses() {
  const w = main.value?.getBoundingClientRect().width || 0
  root.value?.classList.toggle('bp-w2', w >= 640)
  root.value?.classList.toggle('bp-w3', w >= 880)
}
function postHeight() {
  if (!embed || window.parent === window || !root.value) return
  const height = Math.ceil(root.value.getBoundingClientRect().height)
  if (height === last) return
  last = height
  postToParent({ type: 'benchpress:resize', height })
}
onMounted(() => {
  sizeClasses()
  if (typeof ResizeObserver !== 'undefined' && main.value) {
    sizer = new ResizeObserver(sizeClasses)
    sizer.observe(main.value)
  }
  if (!embed) return
  document.documentElement.classList.add('bp-embed')
  postHeight()
  window.addEventListener('load', postHeight)
  if (typeof ResizeObserver !== 'undefined' && root.value) {
    observer = new ResizeObserver(postHeight)
    observer.observe(root.value)
  }
  // ResizeObserver reports on the next frame; a DOM change is reported as soon as Vue has patched it, so the parent
  // never keeps the height of the empty loading shell while the real content is already there.
  if (typeof MutationObserver !== 'undefined' && root.value) {
    mutations = new MutationObserver(postHeight)
    mutations.observe(root.value, { childList: true, subtree: true })
  }
})
onBeforeUnmount(() => {
  sizer?.disconnect()
  observer?.disconnect()
  mutations?.disconnect()
  window.removeEventListener('load', postHeight)
})
</script>

<template>
  <div
    ref="root"
    class="flex flex-col overflow-x-hidden text-ink"
    :class="embed ? 'bg-transparent' : 'min-h-screen bg-canvas'"
    data-testid="guest-shell"
    :data-embed="embed ? '1' : '0'"
  >
    <div
      v-if="connection.offline"
      role="status"
      aria-live="polite"
      class="flex min-h-bc-banner items-center justify-center gap-2 border-b border-bc-warning-line bg-bc-warning-bg px-4 py-1.5 text-center text-sm text-bc-warning-ink"
      data-testid="offline-banner"
    >
      <span class="lucide-wifi-off size-4 shrink-0" aria-hidden="true"></span>
      <span
        ><strong class="font-bold">{{ __('You are offline.') }}</strong> {{ __('Your answers are kept.') }}</span
      >
    </div>

    <header v-if="!embed" class="px-4 pb-2 pt-6 sm:pt-8" data-testid="guest-header">
      <div class="mx-auto flex max-w-[960px] items-center justify-center gap-3">
        <img v-if="logo" :src="logo" :alt="orgName()" class="h-10 max-w-[240px] object-contain" />
        <template v-else>
          <img v-if="mark" :src="mark" alt="" class="size-8 rounded-md object-contain" />
          <span
            v-else
            class="flex size-8 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-fg"
            aria-hidden="true"
            >{{ markInitials() }}</span
          >
          <span class="text-bc-title text-ink">{{ orgName() }}</span>
        </template>
      </div>
    </header>

    <main ref="main" class="mx-auto w-full min-w-0 flex-1 px-4 py-4 sm:py-6" :class="wide ? 'max-w-[960px]' : 'max-w-[640px]'">
      <slot />
    </main>

    <footer v-if="!embed" class="px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-2 text-center text-xs text-ink-muted">
      <a v-if="privacy" :href="privacy" class="underline" rel="noopener" target="_blank">{{ __('Privacy') }}</a>
      <p v-if="showPowered" class="mt-1" data-testid="powered-by">{{ __('Powered by Benchpress Scheduler') }}</p>
    </footer>
    <p v-else-if="showPowered" class="px-4 pb-3 text-center text-xs text-ink-muted" data-testid="powered-by">
      {{ __('Powered by Benchpress Scheduler') }}
    </p>
  </div>
</template>
