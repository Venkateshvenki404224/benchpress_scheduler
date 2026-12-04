<script setup lang="ts">
// First-run checklist (design notes 4.2). Shown until every step is done; then a one-line "You are all set" note
// with Dismiss (remembered in this browser). Steps come from get_dashboard.checklist ({key, done}).
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { session } from '@/stores/session'

const props = defineProps<{ items: { key: string; done: boolean }[]; quiet?: boolean }>()
const emit = defineEmits<{ 'copy-link': [] }>()
const router = useRouter()

const STEPS: Record<string, { label: string; to?: string; action?: 'copy' }> = {
  profile: { label: 'Set up your profile', to: '/settings' },
  availability: { label: 'Set your weekly hours', to: '/availability' },
  event_type: { label: 'Create an event type', to: '/event-types' },
  share: { label: 'Share your link', action: 'copy' },
  calendar: { label: 'Connect your calendar', to: '/integrations' },
}
const alias: Record<string, string> = { hours: 'availability', link: 'share', share_link: 'share', integration: 'calendar', connect_calendar: 'calendar' }

const rows = computed(() =>
  props.items.map((i) => {
    const s = STEPS[alias[i.key] || i.key] || { label: i.key.replace(/_/g, ' '), to: '/' }
    return { key: i.key, done: i.done, ...s }
  }),
)
const allDone = computed(() => rows.value.length > 0 && rows.value.every((r) => r.done))
const doneCount = computed(() => rows.value.filter((r) => r.done).length)

const KEY = 'sched.checklist.dismissed.' + session.user
const dismissed = ref(false)
try {
  dismissed.value = localStorage.getItem(KEY) === '1'
} catch {
  // storage blocked
}
function dismiss() {
  dismissed.value = true
  try {
    localStorage.setItem(KEY, '1')
  } catch {
    // storage blocked
  }
}
function go(r: (typeof rows.value)[number]) {
  if (r.action === 'copy') emit('copy-link')
  else if (r.to) router.push(r.to)
}
</script>

<template>
  <div v-if="allDone && (dismissed || quiet)" class="hidden" data-testid="checklist-dismissed"></div>
  <div
    v-else-if="allDone"
    class="flex flex-wrap items-center gap-3 rounded-md border border-bc-success-line bg-bc-success-bg px-4 py-3 text-sm text-bc-success-ink"
    data-testid="checklist-done"
  >
    <span class="lucide-circle-check size-4 shrink-0" aria-hidden="true"></span>
    <strong class="flex-1 font-bold">{{ __('You are all set') }}</strong>
    <button type="button" class="btn btn-outline btn-sm" data-testid="checklist-dismiss" @click="dismiss">{{ __('Dismiss') }}</button>
  </div>
  <section v-else-if="rows.length" class="panel" data-testid="checklist" :aria-label="__('Get ready in four steps')">
    <div class="panel-header">
      <h2 class="panel-title">{{ __('Get ready in four steps') }}</h2>
      <span class="text-xs font-semibold tabular-nums text-ink-faint">{{ doneCount }} / {{ rows.length }}</span>
    </div>
    <ul class="panel-body divide-y divide-line !py-1">
      <li v-for="r in rows" :key="r.key" class="flex items-center gap-3 py-2.5" :data-testid="'step-' + r.key" :data-done="r.done">
        <span
          class="size-5 shrink-0"
          :class="r.done ? 'lucide-circle-check text-bc-success-ink' : 'lucide-circle text-ink-faint'"
          aria-hidden="true"
        ></span>
        <span class="flex-1 text-sm" :class="r.done ? 'text-ink-muted' : 'font-semibold text-ink'">
          {{ __(r.label) }}<span class="sr-only"> ({{ r.done ? __('done') : __('to do') }})</span>
        </span>
        <button v-if="!r.done" type="button" class="btn btn-outline btn-sm" @click="go(r)">
          {{ r.action === 'copy' ? __('Copy link') : __('Open') }}
        </button>
      </li>
    </ul>
  </section>
</template>
