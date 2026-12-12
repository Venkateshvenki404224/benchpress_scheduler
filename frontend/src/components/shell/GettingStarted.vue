<script setup lang="ts">
// "Getting started" at the foot of the sidebar and the navigation drawer (owner, 11 Dec 2026, after Frappe Helpdesk):
// the product tours this person can take (lib/tours.ts), each with where they stand ("Not started", "3 of 11",
// "Done") and one button that starts, continues or restarts it. Admins get the admin tour; anyone with a host
// profile gets the host tour (an admin who also takes bookings gets both).
import { computed } from 'vue'
import { __ } from '@/i18n'
import { UiButton } from '@/components/ui'
import { isAdmin, session } from '@/stores/session'
import { TOURS, type TourId } from '@/lib/tours'
import { startTour, tour, tourStatus } from '@/stores/tour'

const emit = defineEmits<{ started: [] }>()

const tours = computed(() => {
  const ids: TourId[] = []
  if (isAdmin()) ids.push('admin')
  if (session.host) ids.push('host')
  // Read tour.progress so the lines follow a running tour.
  void tour.progress
  return ids.map((id) => {
    const s = tourStatus(id)
    const running = tour.id === id
    return {
      id,
      label: __(TOURS[id].label),
      blurb: __(TOURS[id].blurb),
      running,
      status: running ? __('In progress, {0} of {1}', [tour.step + 1, s.total]) : s.done ? __('Done') : s.started ? __('{0} of {1}', [s.step, s.total]) : __('{0} steps', [s.total]),
      action: s.done ? __('Take it again') : s.started ? __('Continue') : __('Start'),
      icon: s.done ? 'lucide-rotate-ccw' : 'lucide-play',
      done: s.done,
    }
  })
})

function go(id: TourId, done: boolean) {
  startTour(id, done)
  emit('started')
}
</script>

<template>
  <section v-if="tours.length" class="rounded-surface border border-line bg-paper-2 p-3" aria-labelledby="getting-started-title" data-testid="getting-started">
    <h2 id="getting-started-title" class="flex items-center gap-2 text-sm font-semibold text-ink">
      <span class="lucide-compass size-4 shrink-0 text-ink-2" aria-hidden="true"></span>{{ __('Getting started') }}
    </h2>
    <ul class="mt-2 grid gap-3">
      <li v-for="t in tours" :key="t.id" :data-testid="'tour-' + t.id">
        <div class="flex items-baseline justify-between gap-2">
          <p class="text-sm font-medium text-ink">{{ t.label }}</p>
          <p class="shrink-0 text-xs tabular-nums text-ink-2" :data-testid="'tour-status-' + t.id">{{ t.status }}</p>
        </div>
        <p class="mt-0.5 text-xs text-ink-2">{{ t.blurb }}</p>
        <UiButton
          v-if="!t.running"
          size="sm"
          class="mt-2 w-full"
          :icon="t.icon"
          :label="t.action"
          :aria-label="t.action + ': ' + t.label"
          :data-testid="'tour-start-' + t.id"
          @click="go(t.id, t.done)"
        />
      </li>
    </ul>
  </section>
</template>
