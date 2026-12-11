<script setup lang="ts">
// /book/:host and /book/h/:host (and their /book/e/... embed twins): who this is and what can be booked (plan 40
// G-01, owner fe2). The host's active, non-secret event types as one list; a tap on a row opens its booking page.
// Guest-safe: one rate limited GET (public.get_public_page), no emails, no other people's data.
// Phone first: at 390 px the list runs edge to edge between hairlines; from 640 px it sits in one paper-2 panel.
// No tenant colour here: no row is selected and there is no primary action, so the accent does not appear.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, ApiError } from '@/api'
import { __ } from '@/i18n'
import { connection } from '@/stores/ui'
import { pageTitleFor } from '@/stores/branding'
import { UiLink } from '@/components/ui'
import GuestShell from '@/components/guest/GuestShell.vue'
import HostHeader from '@/components/guest/HostHeader.vue'
import StateScreens, { type GuestState } from '@/components/guest/StateScreens.vue'
import { SLUG_RE, kindLabel, locationLabel, useIsEmbed } from '@/components/guest/guestKit'

interface EventCard {
  slug: string
  title: string
  duration_minutes: number
  color?: string
  kind?: string
  location_type?: string
}
interface HostPageData {
  host: { display_name: string; photo?: string; bio?: string }
  events: EventCard[]
}

const route = useRoute()
const embed = useIsEmbed()
const slug = computed(() => String(route.params.host || ''))
const data = ref<HostPageData | null>(null)
const state = ref<GuestState | 'ready'>('loading')
let seq = 0

async function load() {
  const mine = ++seq
  if (!SLUG_RE.test(slug.value)) {
    state.value = 'notfound'
    return
  }
  state.value = 'loading'
  try {
    const res = await api.get<HostPageData>('public.get_public_page', { event_ref: `h/${slug.value}`, preview: 0 })
    if (mine !== seq) return
    data.value = res
    document.title = pageTitleFor(res.host?.display_name || '')
    state.value = res.events?.length ? 'ready' : 'empty'
  } catch (e) {
    if (mine !== seq) return
    const err = e as ApiError
    if (err.status === 404) state.value = 'notfound'
    else if (err.status === 429) state.value = 'ratelimited'
    else state.value = connection.offline ? 'offline' : 'error'
  }
}
onMounted(load)
watch(slug, load)
// Back online: try again by itself.
watch(
  () => connection.offline,
  (off) => !off && (state.value === 'offline' || state.value === 'error') && load(),
)

function target(ev: EventCard) {
  return { path: `${embed ? '/e' : ''}/${slug.value}/${ev.slug}`, query: route.query }
}
/** "30 min, Jitsi video, Group": parts joined with a comma (ux spec §0). */
function meta(ev: EventCard): string {
  return [__('{0} min', [ev.duration_minutes]), locationLabel(ev.location_type), kindLabel(ev.kind)]
    .filter(Boolean)
    .join(', ')
}
</script>

<template>
  <GuestShell>
    <StateScreens v-if="state === 'loading'" kind="loading" />
    <StateScreens v-else-if="state === 'notfound'" kind="notfound" page />
    <section v-else-if="state === 'empty' && data" data-testid="host-page">
      <HostHeader :name="data.host.display_name" :photo="data.host.photo" :bio="data.host.bio" />
      <StateScreens kind="empty" :name="data.host.display_name" />
    </section>
    <StateScreens v-else-if="state !== 'ready'" :kind="state === 'empty' ? 'error' : state" page @action="load" />

    <section v-else-if="data" data-testid="host-page">
      <HostHeader :name="data.host.display_name" :photo="data.host.photo" :bio="data.host.bio" />
      <h2 class="visually-hidden">{{ __('Meeting types') }}</h2>
      <ul
        class="-mx-4 mt-6 divide-y divide-line border-y border-line w2:mx-0 w2:overflow-hidden w2:rounded-surface w2:border w2:bg-paper-2"
        role="list"
      >
        <li
          v-for="ev in data.events"
          :key="ev.slug"
          class="relative flex min-h-16 items-center gap-3 px-4 py-3 transition-colors duration-micro focus-within:bg-sunk hover:bg-sunk"
        >
          <div class="min-w-0 flex-1">
            <UiLink
              :to="target(ev)"
              tone="ink"
              class="break-words text-md font-semibold decoration-transparent after:absolute after:inset-0 hover:decoration-current focus-visible:decoration-current"
              data-testid="event-card"
              >{{ ev.title }}</UiLink
            >
            <p class="mt-0.5 text-sm tabular-nums text-ink-2">{{ meta(ev) }}</p>
          </div>
          <span class="lucide-chevron-right size-5 shrink-0 text-ink-2 rtl:-scale-x-100" aria-hidden="true"></span>
        </li>
      </ul>
    </section>
  </GuestShell>
</template>
