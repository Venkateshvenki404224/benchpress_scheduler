// Product tour state (lib/tours.ts): which tour runs, at which step, and each tour's progress for Getting started.
// Progress is kept in this browser per signed-in person (localStorage `bp.tour.<user>`): the step reached and whether
// the tour was finished. Nothing goes to the server. Storage that is blocked or full only loses the progress.
import { reactive } from 'vue'
import { session } from '@/stores/session'
import { TOURS, type TourId } from '@/lib/tours'

export interface TourProgress {
  step: number
  done: boolean
}

const key = () => 'bp.tour.' + (session.user || 'guest')

function read(): Partial<Record<TourId, TourProgress>> {
  try {
    const raw = JSON.parse(window.localStorage.getItem(key()) || '{}')
    return raw && typeof raw === 'object' ? raw : {}
  } catch {
    return {}
  }
}
function write() {
  try {
    window.localStorage.setItem(key(), JSON.stringify(tour.progress))
  } catch {
    // Blocked or full storage: the tour still works, it only forgets where it stopped.
  }
}

export const tour = reactive({
  /** The tour that runs, or null. */
  id: null as TourId | null,
  /** Index into TOURS[id].steps. */
  step: 0,
  /** The way the last move went, so a missing optional step is skipped in the same direction. */
  dir: 1 as 1 | -1,
  progress: read() as Partial<Record<TourId, TourProgress>>,
})

function save(step: number, done: boolean) {
  if (!tour.id) return
  tour.progress = { ...tour.progress, [tour.id]: { step, done: done || !!tour.progress[tour.id]?.done } }
  write()
}

/** Start a tour: where it stopped, or from the first step when it was finished or `fresh`. */
export function startTour(id: TourId, fresh = false) {
  const p = tour.progress[id]
  const last = TOURS[id].steps.length - 1
  tour.id = id
  tour.dir = 1
  tour.step = fresh || !p || p.done ? 0 : Math.min(Math.max(p.step, 0), last)
  save(tour.step, false)
}

export function nextStep() {
  if (!tour.id) return
  const last = TOURS[tour.id].steps.length - 1
  if (tour.step >= last) return endTour(true)
  tour.dir = 1
  tour.step += 1
  save(tour.step, false)
}

export function backStep() {
  if (!tour.id || tour.step === 0) return
  tour.dir = -1
  tour.step -= 1
  save(tour.step, false)
}

/** End the tour; `finished` marks it done (the last step's Done), else it can be continued from where it stopped. */
export function endTour(finished = false) {
  if (!tour.id) return
  save(finished ? 0 : tour.step, finished)
  tour.id = null
  tour.step = 0
}

/** For Getting started: "Not started", "3 of 11", "Done". */
export function tourStatus(id: TourId): { started: boolean; done: boolean; step: number; total: number } {
  const p = tour.progress[id]
  return { started: !!p, done: !!p?.done, step: (p?.step ?? 0) + 1, total: TOURS[id].steps.length }
}
