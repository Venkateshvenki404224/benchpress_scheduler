<script setup lang="ts">
// Step 2: the times of the chosen day (owner fe2, T-31; ux spec 44 §4.1 item 4). Each time is a UiButton (Reka
// Primitive) that acts at once: a tap opens the form, there is no Next button. The chosen time is pressed
// (aria-pressed and the accent fill, plus weight, so the state is not colour alone). Group events show
// "{n} seats left" on a second line when the API sends seats_left. The `zone` slot sits right under the heading, so
// the visitor's time zone is beside the times. The heading takes focus after a day is chosen.
//   <SlotList :date="d" :slots="s" :tz="tz" :hour12="h12" :selected="start" :label="fmt" @pick="go">
//     <template #zone><ZonePicker ... /></template>
//   </SlotList>
import { computed, ref } from 'vue'
import { __, plural, pageLocale } from '@/i18n'
import { UiButton } from '@/components/ui'
import type { Slot } from '@/guest/lib'

const props = withDefaults(
  defineProps<{
    date: string
    slots: Slot[]
    tz: string
    hour12: boolean
    selected?: string
    label: (iso: string) => string
    /** The heading's words when they are not "Times on {day}" (the slot-taken view says "Other times on {day}"). */
    title?: string
  }>(),
  { selected: '', title: '' },
)
const emit = defineEmits<{ pick: [string] }>()

const heading = ref<HTMLElement | null>(null)
// "Thursday 17 December": the day as Intl writes it in the page's locale (the date is already in the chosen zone).
const dayLabel = computed(() => {
  if (!props.date) return ''
  try {
    return new Intl.DateTimeFormat(pageLocale(), { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
      .format(new Date(props.date + 'T12:00:00Z'))
      .replace(/,/g, '')
  } catch {
    return props.date
  }
})
const headingText = computed(() => props.title || (props.date ? __('Times on {0}', [dayLabel.value]) : __('Times')))
function seats(n: number): string {
  return plural(n, __('{0} seat left'), __('{0} seats left'))
}
defineExpose({ focus: () => heading.value?.focus(), el: heading })
</script>

<template>
  <section aria-labelledby="slot-heading" data-testid="slot-list">
    <h2 id="slot-heading" ref="heading" tabindex="-1" class="text-md font-semibold text-ink focus:outline-none">
      {{ headingText }}
    </h2>
    <div class="mt-1"><slot name="zone" /></div>
    <p v-if="!date" class="mt-3 text-sm text-ink-2">{{ __('Choose a date to see times.') }}</p>
    <ul v-else class="mt-3 grid grid-cols-2 gap-2" role="list">
      <li v-for="s in slots" :key="s.start">
        <UiButton
          :variant="selected === s.start ? 'primary' : 'secondary'"
          size="touch"
          class="w-full flex-col gap-0 py-1.5 tabular-nums"
          :class="selected === s.start ? 'font-semibold' : ''"
          :aria-pressed="selected === s.start ? 'true' : 'false'"
          data-testid="slot"
          @click="emit('pick', s.start)"
        >
          <!-- T-51 (finish review, booking 2): the time at the body size (text-sm, as the month's dates), not the
               touch button's 16 px, so the times column is not the loudest thing on the page. -->
          <span class="text-sm">{{ label(s.start) }}</span>
          <span v-if="s.seats_left !== undefined && s.seats_left !== null" class="text-xs font-normal">{{ seats(s.seats_left) }}</span>
        </UiButton>
      </li>
    </ul>
  </section>
</template>
