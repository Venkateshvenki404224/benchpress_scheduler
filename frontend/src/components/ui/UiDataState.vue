<script lang="ts">
// UiDataState: the one region that shows a data screen (or a block of one) in its six states: loading, empty, error,
// forbidden (permission denied), offline and ready (plan 40 section 4.3; ux spec 44 section 6.0; 31 section 2.5.6).
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (as div; `as` changes the element); the default skeleton is UiSkeleton, the actions UiButton.
// APG: none (one region: loading, empty, error, forbidden, offline, ready; aria-busy while loading)
//   WAI: https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html
// Keyboard: None of its own; its actions are UiButton.
//
//   const list = createResource({ url: 'host.list_bookings', auto: true })
//   <UiDataState :state="stateOf(list)" :label="__('Bookings')" data-testid="bookings" @retry="list.reload()">
//     <template #loading>...a skeleton in the final layout...</template>
//     <template #empty><UiEmptyState :panel="false" :title="__('No bookings yet')">...</UiEmptyState></template>
//     ...the ready content...
//   </UiDataState>
//
// Props: state ('ready'), label (what loads, with the screen's noun: "Loading {0}", "{0} did not load"), error (a
//   known server message, an ApiError with a code, shows as a second line), forbiddenText (the screen's line;
//   default "Ask a Scheduler admin in your workspace for access."), homeTo (the "Go to Dashboard" target on
//   forbidden; default '/' in the host app, none on guest pages; null hides it), delay (ms before the default
//   skeleton shows, 1000), rows (3), headingLevel (2), as ('div'). Emits retry ("Try again" on error and offline
//   shows only when a @retry listener is set).
// Slots, one per state: loading, empty, error ({error, retry}), forbidden, offline; the default slot is ready. A state
//   without its slot shows the standard words of ux spec 6.0 (loading: nothing for `delay` ms, then UiSkeleton);
//   empty without a slot shows the default slot, as the T-08 stub did. The error words never blame the connection
//   (48 M10): a lost connection is the offline state, so 'error' means the server failed ("The server ran into a
//   problem. Trying again may help.").
// The root carries data-state="<state>" and aria-busy="true" while loading; attributes (data-testid, class) land on it.
//
// stateOf(resource, isEmpty?, { offline? }) maps a frappe-ui resource ({loading, data, error}) to a state:
//   - an error with no data: ApiError status 403 -> 'forbidden'; status 0, 502, 503 or 504, a network TypeError, or
//     the offline flag (stores/ui.ts `connection.offline`) -> 'offline'; anything else -> 'error';
//   - no data yet: 'loading' (or 'offline' when the offline flag is set and nothing is loading);
//   - data: 'empty' when isEmpty says so (a boolean, or a function of the data; default: an empty array), else
//     'ready'. Data already shown stays shown when a reload fails (ux 6.0: "keeps it and adds nothing").
import { unref, type MaybeRef } from 'vue'
import { connection } from '@/stores/ui'
import type { UiDataStatus } from './types'

/** Statuses that mean "no answer from the server": the request never arrived or a proxy said the app is away. */
export const OFFLINE_STATUSES: readonly number[] = [0, 502, 503, 504]

/** What a failed load means: forbidden (403), offline (no answer, 502/503/504, the offline flag) or error. */
export function failureState(error: unknown, offline: boolean = connection.offline): 'forbidden' | 'offline' | 'error' {
  const e = (error ?? null) as { status?: unknown; name?: unknown } | null
  const status = e && e.status !== undefined && e.status !== null && e.status !== '' ? Number(e.status) : NaN
  if (status === 403) return 'forbidden'
  if (offline || OFFLINE_STATUSES.includes(status) || e?.name === 'TypeError') return 'offline'
  return 'error'
}

export interface UiResourceLike {
  loading?: boolean
  data?: unknown
  error?: unknown
}

/** The state of a frappe-ui resource (or anything with loading, data and error) for UiDataState. */
export function stateOf<T extends UiResourceLike>(
  resource: MaybeRef<T | null | undefined>,
  isEmpty?: boolean | ((data: NonNullable<T['data']>) => boolean),
  options: { offline?: boolean } = {},
): UiDataStatus {
  const r = unref(resource)
  const offline = options.offline ?? connection.offline
  const data = r?.data
  const has = data !== undefined && data !== null
  if (!has) {
    if (r?.error) return failureState(r.error, offline)
    return offline && !r?.loading ? 'offline' : 'loading'
  }
  const empty =
    typeof isEmpty === 'function' ? isEmpty(data as NonNullable<T['data']>) : isEmpty ?? (Array.isArray(data) && data.length === 0)
  return empty ? 'empty' : 'ready'
}
</script>

<script setup lang="ts">
import { __ } from '@/i18n'
import { computed, onUnmounted, ref, useSlots, watch } from 'vue'
import { Primitive, type AsTag } from 'reka-ui'
import type { Component } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { boot } from '@/boot'
import UiButton from './UiButton.vue'
import UiSkeleton from './UiSkeleton.vue'

defineOptions({ name: 'UiDataState' })

const props = withDefaults(
  defineProps<{
    state?: UiDataStatus
    label?: string
    error?: unknown
    forbiddenText?: string
    homeTo?: RouteLocationRaw | null
    delay?: number
    rows?: number
    headingLevel?: 2 | 3
    as?: AsTag | Component
    /** The retry handler (@retry); declared as a prop so the "Try again" button shows only when someone listens. */
    onRetry?: () => void
  }>(),
  {
    state: 'ready',
    label: undefined,
    error: undefined,
    forbiddenText: undefined,
    homeTo: undefined,
    delay: 1000,
    rows: 3,
    headingLevel: 2,
    as: 'div',
    onRetry: undefined,
  },
)

const thisPage = __('This page')
const slots = useSlots()
const own = computed(() => props.state !== 'ready' && !!slots[props.state])
const home = computed<RouteLocationRaw | null>(() => (props.homeTo !== undefined ? props.homeTo : boot.kind === 'host' ? '/' : null))
const heading = computed(() => 'h' + props.headingLevel)
const detail = computed(() => {
  const e = props.error as { code?: string | null; messages?: string[]; message?: string } | null | undefined
  if (!e?.code) return ''
  const m = Array.isArray(e.messages) && e.messages.length ? e.messages[0] : ''
  return typeof m === 'string' ? m : ''
})
function retry() {
  props.onRetry?.()
}

// Loading shows nothing for `delay` ms (ux spec 44 section 0), then the skeleton.
const slow = ref(props.delay <= 0)
let timer: number | undefined
watch(
  () => props.state,
  (s) => {
    if (timer) window.clearTimeout(timer)
    timer = undefined
    if (s !== 'loading') return
    slow.value = props.delay <= 0
    if (!slow.value) timer = window.setTimeout(() => (slow.value = true), props.delay)
  },
  { immediate: true },
)
onUnmounted(() => timer && window.clearTimeout(timer))
</script>

<template>
  <Primitive :as="as" :data-state="state" :aria-busy="state === 'loading' ? 'true' : undefined" class="min-w-0">
    <slot v-if="own" :name="state" :error="error" :retry="retry" />

    <template v-else-if="state === 'loading'">
      <span class="sr-only">{{ label ? __('Loading {0}', [label]) : __('Loading') }}</span>
      <UiSkeleton v-if="slow" :rows="rows" :delay="0" :announce="false" />
    </template>

    <div v-else-if="state === 'error'" role="alert" class="max-w-[30rem] py-2" data-part="error">
      <component :is="heading" class="text-md font-semibold text-ink">{{ __('{0} did not load', [label || thisPage]) }}</component>
      <p class="mt-1 text-sm text-ink-2">{{ __('The server ran into a problem. Trying again may help.') }}</p>
      <p v-if="detail" class="mt-1 text-sm text-ink-2">{{ detail }}</p>
      <UiButton v-if="onRetry" class="mt-4" variant="secondary" :label="__('Try again')" data-part="retry" @click="retry" />
    </div>

    <div v-else-if="state === 'forbidden'" class="max-w-[30rem] py-2" data-part="forbidden">
      <component :is="heading" class="text-md font-semibold text-ink">{{ __('You cannot see this') }}</component>
      <p class="mt-1 text-sm text-ink-2">{{ forbiddenText || __('Ask a Scheduler admin in your workspace for access.') }}</p>
      <UiButton v-if="home" class="mt-4" variant="secondary" :to="home" :label="__('Go to Dashboard')" data-part="home" />
    </div>

    <div v-else-if="state === 'offline'" class="max-w-[30rem] py-2" data-part="offline">
      <component :is="heading" class="text-md font-semibold text-ink">{{ __('You are offline') }}</component>
      <p class="mt-1 text-sm text-ink-2">{{ __('This page needs a connection to load. It loads when you are back online.') }}</p>
      <UiButton v-if="onRetry" class="mt-4" variant="secondary" :label="__('Try again')" data-part="retry" @click="retry" />
    </div>

    <slot v-else />
  </Primitive>
</template>
