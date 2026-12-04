<script setup lang="ts">
// /book/:host (and /book/e/:host for the embed): the host's active, non-secret event types. One tap opens a booking
// page. Guest-safe: one rate limited GET (public.get_public_page), no emails, no other people's data.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api, ApiError } from '@/api'
import { __ } from '@/i18n'
import { connection } from '@/stores/ui'
import { pageTitleFor } from '@/stores/branding'
import GuestShell from '@/components/guest/GuestShell.vue'
import HostHeader from '@/components/guest/HostHeader.vue'
import StateScreens, { type GuestState } from '@/components/guest/StateScreens.vue'
import { SLUG_RE, locationLabel, readableOn, safeColor, useIsEmbed } from '@/components/guest/guestKit'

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
function meta(ev: EventCard): string {
  const parts = [__('{0} min', [ev.duration_minutes])]
  const where = locationLabel(ev.location_type)
  if (where) parts.push(where)
  return parts.join(' · ')
}
function bar(ev: EventCard): string {
  return safeColor(ev.color) || 'rgb(var(--bc-brand))'
}
function labelColor(ev: EventCard): string {
  return safeColor(ev.color) ? readableOn(safeColor(ev.color)) : 'rgb(var(--bc-brand-fg))'
}
</script>

<template>
  <GuestShell wide>
    <StateScreens v-if="state === 'loading'" kind="loading" />
    <StateScreens v-else-if="state === 'notfound'" kind="notfound" />
    <StateScreens v-else-if="state === 'empty'" kind="empty" :name="data?.host?.display_name" />
    <StateScreens v-else-if="state !== 'ready'" :kind="state" @action="load" />

    <section v-else-if="data" class="mx-auto max-w-[880px]" data-testid="host-page">
      <div class="panel p-4 sm:p-6">
        <HostHeader :name="data.host.display_name" :photo="data.host.photo" :bio="data.host.bio" />
      </div>
      <h2 class="sr-only">{{ __('Meeting types') }}</h2>
      <ul class="mt-4 grid gap-3 sm:grid-cols-2" role="list">
        <li v-for="ev in data.events" :key="ev.slug" class="min-w-0">
          <RouterLink
            :to="target(ev)"
            class="group relative flex min-h-[88px] min-w-0 flex-col justify-center overflow-hidden rounded-md border border-line bg-surface py-3 pl-5 pr-4 shadow-bc-card transition duration-150 hover:border-line-strong hover:shadow-bc-raised focus-visible:shadow-bc-focus focus-visible:outline-none sm:min-h-[96px]"
            data-testid="event-card"
          >
            <span class="absolute inset-y-0 left-0 w-1.5" :style="{ backgroundColor: bar(ev) }" aria-hidden="true"></span>
            <span class="break-words text-bc-body-lg font-bold text-ink">{{ ev.title }}</span>
            <span class="mt-0.5 flex flex-wrap items-center gap-x-2 text-sm text-ink-muted">
              <span>{{ meta(ev) }}</span>
              <span
                v-if="ev.kind && ev.kind !== 'One-on-one'"
                class="rounded-pill px-2 py-0.5 text-xs font-semibold"
                :style="{ backgroundColor: bar(ev), color: labelColor(ev) }"
                >{{ ev.kind }}</span
              >
            </span>
            <span
              class="lucide-chevron-right absolute right-3 top-1/2 size-5 -translate-y-1/2 text-ink-faint transition group-hover:translate-x-0.5"
              aria-hidden="true"
            ></span>
          </RouterLink>
        </li>
      </ul>
    </section>
  </GuestShell>
</template>
