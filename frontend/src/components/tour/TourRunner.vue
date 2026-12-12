<script setup lang="ts">
// Runs the product tour that stores/tour.ts says is on (lib/tours.ts): for each step it goes to the step's screen
// (or Settings section), waits for the element to point at, scrolls it into view, dims the rest of the screen
// around it (a spotlight that never blocks a click) and shows the step in UiCoachMark beside it. A step that asks
// the person to do something moves on by itself once it is done (`advance`). An optional step whose element is not
// there is skipped in the direction the person was going. A coach mark for an element inside a dialog (Settings) is
// put inside that dialog, so it can take focus and does not count as a click outside the dialog.
// The spotlight sits just under dialogs and menus (z-modal - 1), so what the person opens during a step is never dimmed;
// inside a dialog there is no spotlight (the dialog's own backdrop already dims the page).
// Mounted by AppShell only while a tour runs.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { __ } from '@/i18n'
import { UiCoachMark } from '@/components/ui'
import { TOURS } from '@/lib/tours'
import { backStep, endTour, nextStep, tour } from '@/stores/tour'

const route = useRoute()
const router = useRouter()

const current = computed(() => (tour.id ? TOURS[tour.id] : null))
const step = computed(() => current.value?.steps[tour.step] ?? null)
const total = computed(() => current.value?.steps.length ?? 0)
const last = computed(() => tour.step === total.value - 1)

const el = ref<HTMLElement | null>(null)
const portal = ref<HTMLElement | null>(null)
const ready = ref(false)
const rect = ref<{ top: number; left: number; width: number; height: number } | null>(null)

const visible = (e: Element | null): e is HTMLElement => !!e && e instanceof HTMLElement && e.getClientRects().length > 0
const find = (sels: string[]) => {
  for (const s of sels) {
    const hit = [...document.querySelectorAll(s)].find(visible)
    if (hit) return hit as HTMLElement
  }
  return null
}
const sleep = (ms: number) => new Promise((r) => window.setTimeout(r, ms))

let run = 0
async function show() {
  const mine = ++run
  ready.value = false
  el.value = null
  rect.value = null
  const s = step.value
  if (!s) return
  // 1. The step's screen. Settings sections are `?settings=<key>` on the path; a page step closes Settings.
  if (s.at) {
    const onIt = s.at.match ? s.at.match.test(route.path) : route.path === s.at.path
    const wantSettings = s.at.settings
    if (!onIt || route.query.settings !== wantSettings) {
      const path = onIt ? route.path : s.at.path
      await router.push({ path, query: wantSettings ? { settings: wantSettings } : {} }).catch(() => {})
    }
  }
  // 2. The element: up to 4 s for the screen to load it.
  let hit: HTMLElement | null = null
  if (s.target?.length) {
    for (let t = 0; t < 40 && !hit; t++) {
      if (mine !== run) return
      hit = find(s.target)
      if (!hit) await sleep(100)
    }
    if (!hit && s.optional) {
      if (tour.dir < 0 && tour.step > 0) backStep()
      else nextStep()
      return
    }
  }
  if (mine !== run) return
  if (hit) {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    hit.scrollIntoView({ block: 'center', inline: 'nearest', behavior: reduce ? 'auto' : 'smooth' })
    await sleep(reduce ? 30 : 320)
    if (mine !== run) return
  }
  el.value = hit
  portal.value = (hit?.closest('[role="dialog"]:not([data-coachmark])') as HTMLElement | null) ?? null
  ready.value = true
}

watch(() => [tour.id, tour.step] as const, show, { immediate: true })

// The spotlight follows the element while the page scrolls or resizes.
let frame = 0
function track() {
  const e = el.value
  if (e && e.isConnected) {
    const r = e.getBoundingClientRect()
    const pad = 6
    const next = { top: r.top - pad, left: r.left - pad, width: r.width + pad * 2, height: r.height + pad * 2 }
    const p = rect.value
    if (!p || p.top !== next.top || p.left !== next.left || p.width !== next.width || p.height !== next.height) rect.value = next
  } else if (rect.value) rect.value = null
  frame = window.requestAnimationFrame(track)
}
frame = window.requestAnimationFrame(track)

// A step that asks for an action moves on once it is done.
let poll = 0
watch(
  step,
  (s) => {
    window.clearInterval(poll)
    const a = s?.advance
    if (!a) return
    const at = tour.step
    poll = window.setInterval(() => {
      if (tour.step !== at || !tour.id) return window.clearInterval(poll)
      const byRoute = a.route ? a.route.test(router.currentRoute.value.path) : false
      const bySel = a.selector ? !!find([a.selector]) : false
      if (byRoute || bySel) {
        window.clearInterval(poll)
        nextStep()
      }
    }, 300)
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  run++
  window.cancelAnimationFrame(frame)
  window.clearInterval(poll)
})
</script>

<template>
  <div
    v-if="ready && rect && !portal"
    class="pointer-events-none fixed z-[calc(var(--z-modal)-1)] rounded-surface"
    :style="{ top: rect.top + 'px', left: rect.left + 'px', width: rect.width + 'px', height: rect.height + 'px', boxShadow: '0 0 0 9999px var(--color-scrim)' }"
    aria-hidden="true"
    data-testid="tour-spotlight"
  ></div>
  <UiCoachMark
    v-if="step"
    :open="ready"
    :reference="el"
    :portal-to="portal"
    :title="__(step.title)"
    :step="tour.step + 1"
    :total="total"
    :side="step.side"
    :align="step.align"
    :hint="step.hint ? __(step.hint) : undefined"
    :next-label="last ? __('Done') : __('Next')"
    @next="nextStep"
    @back="backStep"
    @end="endTour()"
  >
    <p>{{ __(step.body) }}</p>
  </UiCoachMark>
</template>
