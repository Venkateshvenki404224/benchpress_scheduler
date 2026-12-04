<script setup lang="ts">
// Step 2: the times of the chosen day, one 44 px button each (plain buttons, not a listbox). Group events show
// "{n} seats left" when the API sends seats_left. The heading takes focus after a day is chosen on a phone.
import { computed, ref } from 'vue'
import { __ } from '@/i18n'
import type { Slot } from '@/guest/lib'

const props = defineProps<{
  date: string
  slots: Slot[]
  tz: string
  hour12: boolean
  selected?: string
  label: (iso: string) => string
}>()
const emit = defineEmits<{ pick: [string] }>()

const heading = ref<HTMLElement | null>(null)
const dayLabel = computed(() => {
  if (!props.date) return ''
  try {
    return new Intl.DateTimeFormat(undefined, { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' })
      .format(new Date(props.date + 'T12:00:00Z'))
      .replace(/,/g, '')
  } catch {
    return props.date
  }
})
function seats(n: number): string {
  return n === 1 ? __('1 seat left') : __('{0} seats left', [n])
}
defineExpose({ focus: () => heading.value?.focus(), el: heading })
</script>

<template>
  <section aria-labelledby="slot-heading" data-testid="slot-list">
    <h2 id="slot-heading" ref="heading" tabindex="-1" class="mb-3 whitespace-nowrap text-base font-bold text-ink focus:outline-none">
      {{ date ? __('Times on {0}', [dayLabel]) : __('Times') }}
    </h2>
    <p v-if="!date" class="text-sm text-ink-muted">{{ __('Choose a date to see times.') }}</p>
    <div v-else class="relative">
      <ul class="slot-scroll grid grid-cols-2 gap-2 w2:max-h-[400px] w2:overflow-y-auto w2:pb-6 w2:pr-1" role="list">
      <li v-for="s in slots" :key="s.start">
        <button
          type="button"
          class="btn min-h-11 w-full justify-center gap-2 px-2 text-sm tabular-nums lg:min-h-9"
          :class="selected === s.start ? 'btn-primary' : 'btn-outline'"
          :aria-pressed="selected === s.start"
          data-testid="slot"
          @click="emit('pick', s.start)"
        >
          <span>{{ label(s.start) }}</span>
          <span v-if="s.seats_left !== undefined && s.seats_left !== null" class="text-xs font-normal opacity-80">{{
            seats(s.seats_left)
          }}</span>
        </button>
      </li>
      </ul>
      <div class="pointer-events-none absolute inset-x-0 bottom-0 hidden h-8 bg-gradient-to-t from-surface to-transparent w2:block" aria-hidden="true"></div>
    </div>
  </section>
</template>
