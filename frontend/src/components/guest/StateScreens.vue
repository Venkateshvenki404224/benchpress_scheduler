<script setup lang="ts">
// Every public state screen, with the words of docs/45-design-notes.md §3.1 (owner fe2).
//   <StateScreens kind="notfound" />
//   <StateScreens kind="nomonth" @action="nextMonth()" />
//   <StateScreens kind="outside" :earliest="'8 Dec'" :latest="'8 Mar'" who="Demo Host" @action="firstOpenDate()" />
// kind: loading | notfound | empty | nomonth | outside | toosoon | error | offline | ratelimited | slottaken | emailcap
// The action button (when the state has one) emits `action`. Plain text only, nothing is rendered as HTML.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { __ } from '@/i18n'

export type GuestState =
  | 'loading'
  | 'notfound'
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
    name?: string // {name} of the host or team ("empty")
    who?: string // host or team ("outside")
    earliest?: string
    latest?: string
    notice?: string // "2 hours" ("toosoon")
    busy?: boolean // action button shows a spinner
    rows?: number
  }>(),
  { name: '', who: '', earliest: '', latest: '', notice: '', busy: false, rows: 2 },
)
const emit = defineEmits<{ action: [] }>()

interface Words {
  icon: string
  tone: 'neutral' | 'warning' | 'danger' | 'info'
  title: string
  body: string
  action?: string
}

const words = computed<Words | null>(() => {
  switch (props.kind) {
    case 'notfound':
      return {
        icon: 'lucide-link-2-off',
        tone: 'neutral',
        title: __('Page not found'),
        body: __('This link is not valid, or it has expired. Check the address, or ask the person who sent it.'),
      }
    case 'empty':
      return {
        icon: 'lucide-calendar-x',
        tone: 'neutral',
        title: __('Nothing to book right now'),
        body: __('{0} has no meeting types open. Please check back later.', [props.name || __('This host')]),
      }
    case 'nomonth':
      return {
        icon: 'lucide-calendar-search',
        tone: 'neutral',
        title: __('No times this month'),
        body: __('Try next month.'),
        action: __('Next month'),
      }
    case 'outside':
      return {
        icon: 'lucide-calendar-range',
        tone: 'info',
        title: __('That date is not open for booking'),
        body: __('{0} takes bookings from {1} up to {2}. Pick a date in that range.', [
          props.who || __('The host'),
          props.earliest,
          props.latest,
        ]),
        action: __('Show first open date'),
      }
    case 'toosoon':
      return {
        icon: 'lucide-hourglass',
        tone: 'info',
        title: __('That time is too soon'),
        body: __('This meeting needs at least {0} of notice. Please pick a later time.', [props.notice]),
        action: __('Show other times'),
      }
    case 'error':
      return {
        icon: 'lucide-circle-alert',
        tone: 'danger',
        title: __('Something went wrong'),
        body: __('We could not load this. Check your connection and try again.'),
        action: __('Retry'),
      }
    case 'offline':
      return {
        icon: 'lucide-wifi-off',
        tone: 'warning',
        title: __('You are offline'),
        body: __('Your answers are kept. We will let you continue when you are back online.'),
        action: __('Try again'),
      }
    case 'ratelimited':
      return {
        icon: 'lucide-timer',
        tone: 'warning',
        title: __('Too many tries'),
        body: __('Please wait a few minutes and try again.'),
        action: __('Try again'),
      }
    case 'slottaken':
      return {
        icon: 'lucide-clock-alert',
        tone: 'warning',
        title: __('That time was just taken'),
        body: __('Please pick another time. Your answers are still here.'),
        action: __('Show other times'),
      }
    case 'emailcap':
      return {
        icon: 'lucide-mail-warning',
        tone: 'warning',
        title: __('Too many open bookings'),
        body: __('This email already has the most bookings we allow at once. Cancel one, or wait until one has passed.'),
      }
    default:
      return null
  }
})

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

// The skeleton appears after 300 ms so a fast load does not flash.
const showSkeleton = ref(false)
let skTimer: number | undefined
onMounted(() => {
  skTimer = window.setTimeout(() => (showSkeleton.value = true), 300)
})
onBeforeUnmount(() => window.clearTimeout(skTimer))

const toneIcon: Record<string, string> = {
  neutral: 'bg-subtle text-ink-muted',
  info: 'bg-bc-info-bg text-bc-info-ink',
  warning: 'bg-bc-warning-bg text-bc-warning-ink',
  danger: 'bg-bc-danger-bg text-bc-danger-ink',
}
</script>

<template>
  <div v-if="kind === 'loading'" aria-busy="true" data-testid="state-loading">
    <span class="sr-only">{{ __('Loading') }}</span>
    <div v-if="showSkeleton" class="space-y-4" aria-hidden="true">
      <div class="flex items-center gap-4">
        <div class="skeleton size-14 shrink-0 rounded-full sm:size-[72px]"></div>
        <div class="flex-1 space-y-2">
          <div class="skeleton h-6 w-2/3 rounded-md"></div>
          <div class="skeleton h-4 w-1/2 rounded-md"></div>
        </div>
      </div>
      <div class="grid gap-3 sm:grid-cols-2">
        <div v-for="i in rows" :key="i" class="skeleton h-[88px] rounded-md"></div>
      </div>
    </div>
  </div>

  <div
    v-else-if="words"
    class="mx-auto flex max-w-[420px] flex-col items-center px-4 py-10 text-center"
    :role="kind === 'error' || kind === 'ratelimited' || kind === 'slottaken' ? 'alert' : 'status'"
    :data-testid="'state-' + kind"
  >
    <span class="flex size-14 items-center justify-center rounded-full" :class="toneIcon[words.tone]" aria-hidden="true">
      <span class="size-7" :class="words.icon"></span>
    </span>
    <h2 class="mt-4 text-bc-title text-ink">{{ words.title }}</h2>
    <p class="mt-1 text-bc-body-lg text-ink-muted">{{ words.body }}</p>
    <button
      v-if="words.action"
      type="button"
      class="btn btn-primary btn-lg mt-6 min-h-bc-touch min-w-[160px]"
      :disabled="busy || (kind === 'ratelimited' && wait > 0)"
      data-testid="state-action"
      @click="emit('action')"
    >
      {{ kind === 'ratelimited' && wait > 0 ? __('{0} ({1} s)', [words.action, wait]) : words.action }}
    </button>
  </div>
</template>
