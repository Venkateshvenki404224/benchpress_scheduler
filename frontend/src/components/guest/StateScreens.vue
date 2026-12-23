<script setup lang="ts">
// Every public state screen (owner fe2; words: docs/ui-redesign/44-ux-spec.md §4.2 and §7.1, plan 40 G-02).
//   <StateScreens kind="notfound" page />                       a whole page: the heading is the page's h1
//   <StateScreens kind="nomonth" month="January 2027" @action="nextMonth()" />
//   <StateScreens kind="outside" earliest="8 Dec" latest="8 Mar" who="Demo Host" @action="firstOpenDate()" />
//   <StateScreens kind="notfound" page :action-to="'/demo-host1'" />   adds "See other meeting types"
// kind: loading | notfound | expired | empty | nomonth | outside | toosoon | error | offline | ratelimited | slottaken
//   | emailcap. Each says what happened and what to do, with at most one action (a UiButton; it emits `action`, or
//   follows `actionTo` on notfound). Words are our own: a server sentence is never shown. Plain text only.
// Loading shows nothing for the first second, then a skeleton in the final layout (plan 40 §4.3).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { RouteLocationRaw } from 'vue-router'
import { __ } from '@/i18n'
import { UiButton } from '@/components/ui'

export type GuestState =
  | 'loading'
  | 'notfound'
  | 'expired'
  | 'empty'
  | 'nomonth'
  | 'outside'
  | 'toosoon'
  | 'error'
  | 'offline'
  | 'ratelimited'
  | 'slottaken'
  | 'emailcap'

const props = withDefaults(
  defineProps<{
    kind: GuestState
    name?: string // host or team ("empty")
    who?: string // host or team ("outside")
    earliest?: string
    latest?: string
    notice?: string // "2 hours" ("toosoon")
    month?: string // "January 2027" ("nomonth")
    busy?: boolean // the action button shows it is working
    rows?: number // skeleton rows
    /** The state is the whole page: its heading is the page's h1. */
    page?: boolean
    /** notfound only: where "See other meeting types" leads (the host's page). No button when empty. */
    actionTo?: RouteLocationRaw
  }>(),
  { name: '', who: '', earliest: '', latest: '', notice: '', month: '', busy: false, rows: 3, page: false, actionTo: undefined },
)
const emit = defineEmits<{ action: [] }>()

interface Words {
  icon: string
  title: string
  body: string
  action?: string
}

const words = computed<Words | null>(() => {
  const thisHost = __('This host')
  const theHost = __('The host')
  switch (props.kind) {
    case 'notfound':
      return {
        icon: 'lucide-link-2-off',
        title: __('Page not found'),
        body: __('This link does not lead to an open booking page. Check the address, or ask the person who sent it.'),
        action: props.actionTo ? __('See other meeting types') : undefined,
      }
    case 'expired':
      return {
        icon: 'lucide-link-2-off',
        title: __('This link no longer works'),
        body: __(
          'Links stop working after a booking is changed or cancelled, and after the meeting. Use the link in the newest email about this booking.',
        ),
      }
    case 'empty':
      return {
        icon: 'lucide-calendar-x',
        title: __('Nothing to book right now'),
        body: __('{0} has no meeting types open. Check back later.', [props.name || thisHost]),
      }
    case 'nomonth':
      return {
        icon: 'lucide-calendar-search',
        title: props.month ? __('No times in {0}', [props.month]) : __('No times this month'),
        body: __('Try the next month.'),
        action: __('Next month'),
      }
    case 'outside':
      return {
        icon: 'lucide-calendar-range',
        title: __('That date is not open for booking'),
        body: __('{0} takes bookings from {1} up to {2}. Pick a date in that range.', [props.who || theHost, props.earliest, props.latest]),
        action: __('Show first open date'),
      }
    case 'toosoon':
      return {
        icon: 'lucide-hourglass',
        title: __('That time is too soon'),
        body: __('This meeting needs at least {0} of notice. Pick a later time.', [props.notice]),
        action: __('Show other times'),
      }
    case 'error':
      return {
        icon: 'lucide-circle-alert',
        title: __('This page did not load'),
        body: __('Check your connection and try again.'),
        action: __('Try again'),
      }
    case 'offline':
      return {
        icon: 'lucide-wifi-off',
        title: __('You are offline'),
        body: __('This page needs a connection to load. It loads by itself when you are back online.'),
        action: __('Try again'),
      }
    case 'ratelimited':
      return {
        icon: 'lucide-timer',
        title: __('Too many tries'),
        body: __('Wait a few minutes, then try again.'),
        action: __('Try again'),
      }
    case 'slottaken':
      return {
        icon: 'lucide-clock-alert',
        title: __('That time was just taken'),
        body: __('Pick another time. Your answers are kept.'),
        action: __('Show other times'),
      }
    case 'emailcap':
      return {
        icon: 'lucide-mail-warning',
        title: __('Too many open bookings'),
        body: __(
          'This email address already has the most open bookings allowed. Cancel one, or wait until one has passed.',
        ),
        action: __('Back to times'),
      }
    default:
      return null
  }
})

const heading = computed(() => (props.page ? 'h1' : 'h2'))
// Errors that stop the visitor are announced at once; the others politely.
const role = computed(() => (['error', 'ratelimited', 'slottaken'].includes(props.kind) ? 'alert' : 'status'))

// Rate limit: the button counts down 60 s before it can be used again.
const wait = ref(0)
let timer: number | undefined
function startWait() {
  wait.value = 60
  window.clearInterval(timer)
  timer = window.setInterval(() => {
    wait.value -= 1
    if (wait.value <= 0) window.clearInterval(timer)
  }, 1000)
}
onMounted(() => props.kind === 'ratelimited' && startWait())
watch(
  () => props.kind,
  (k) => k === 'ratelimited' && startWait(),
)
onBeforeUnmount(() => window.clearInterval(timer))

const actionLabel = computed(() => {
  const a = words.value?.action || ''
  return props.kind === 'ratelimited' && wait.value > 0 ? __('{0} ({1} s)', [a, wait.value]) : a
})
const linkAction = computed(() => (props.kind === 'notfound' && props.actionTo ? props.actionTo : undefined))

// Nothing for the first second, so a fast load does not flash; then the skeleton.
const showSkeleton = ref(false)
let skTimer: number | undefined
onMounted(() => {
  skTimer = window.setTimeout(() => (showSkeleton.value = true), 1000)
})
onBeforeUnmount(() => window.clearTimeout(skTimer))
</script>

<template>
  <div v-if="kind === 'loading'" class="min-h-64" aria-busy="true" data-testid="state-loading">
    <span class="visually-hidden">{{ __('Loading') }}</span>
    <div v-if="showSkeleton" class="flex flex-col gap-6" aria-hidden="true">
      <div class="flex items-center gap-4">
        <div class="size-16 shrink-0 rounded-full bg-sunk"></div>
        <div class="flex flex-1 flex-col gap-2">
          <div class="h-6 w-2/3 rounded-control bg-sunk"></div>
          <div class="h-4 w-1/2 rounded-control bg-sunk"></div>
        </div>
      </div>
      <div class="flex flex-col gap-2">
        <div v-for="i in rows" :key="i" class="h-16 rounded-control bg-sunk"></div>
      </div>
    </div>
  </div>

  <div
    v-else-if="words"
    class="mx-auto flex max-w-md flex-col items-center px-4 py-10 text-center"
    :role="role"
    :data-testid="'state-' + kind"
  >
    <span class="flex size-12 items-center justify-center rounded-full bg-sunk text-ink-2" aria-hidden="true">
      <span class="size-6" :class="words.icon"></span>
    </span>
    <component :is="heading" class="mt-4 text-lg font-semibold text-ink" data-testid="state-title">{{ words.title }}</component>
    <p class="mt-2 text-md text-ink-2" data-testid="state-body">{{ words.body }}</p>
    <UiButton
      v-if="words.action && linkAction"
      :to="linkAction"
      variant="primary"
      size="touch"
      class="mt-6 min-w-40 tabular-nums"
      :label="actionLabel"
      data-testid="state-action"
    />
    <UiButton
      v-else-if="words.action"
      variant="primary"
      size="touch"
      class="mt-6 min-w-40 tabular-nums"
      :label="actionLabel"
      :loading="busy"
      :disabled="kind === 'ratelimited' && wait > 0"
      data-testid="state-action"
      @click="emit('action')"
    />
  </div>
</template>
