// UI store (AF §6.2, design/shell.md §3): connection state for the offline banner.
// The idle sign-out timer lives in components/IdleSignOut.vue.
import { reactive } from 'vue'

const RETRY_SECONDS = 10
const BACK_ONLINE_MS = 4000

export const connection = reactive({
  offline: false,
  /** "Back online." shown for 4 s after the link returns. */
  backOnline: false,
  checking: false,
  /** Seconds until the next automatic ping while offline. */
  retryIn: RETRY_SECONDS,
  /** Consecutive network-level failures (fetch TypeError, 502, 503, 504). */
  failures: 0,
})

let ticker: number | undefined
let backTimer: number | undefined
let rawFetch: typeof fetch = (...args) => window.fetch(...args)

/** net.ts hands over the unwrapped fetch so pings are not counted twice. */
export function setRawFetch(f: typeof fetch) {
  rawFetch = f
}

function goOffline() {
  if (backTimer) window.clearTimeout(backTimer)
  connection.backOnline = false
  if (connection.offline) return
  connection.offline = true
  connection.retryIn = RETRY_SECONDS
  ticker = window.setInterval(() => {
    if (connection.checking) return
    connection.retryIn -= 1
    if (connection.retryIn <= 0) ping()
  }, 1000)
}

function markOnline() {
  connection.failures = 0
  if (!connection.offline) return
  connection.offline = false
  if (ticker) window.clearInterval(ticker)
  ticker = undefined
  connection.backOnline = true
  backTimer = window.setTimeout(() => (connection.backOnline = false), BACK_ONLINE_MS)
}

/** GET /api/method/ping. Only a successful ping ends the offline state. */
export async function ping(): Promise<boolean> {
  connection.checking = true
  try {
    const res = await rawFetch('/api/method/ping', { cache: 'no-store', credentials: 'same-origin' })
    if (res.ok) {
      markOnline()
      return true
    }
  } catch {
    // still offline
  } finally {
    connection.checking = false
    connection.retryIn = RETRY_SECONDS
  }
  return false
}

/** A request failed at network level (or 502/503/504). Two in a row show the banner. */
export function reportNetworkFailure() {
  connection.failures += 1
  if (connection.failures >= 2) goOffline()
}

/** A request reached the server and got an answer (any status except 502/503/504). */
export function reportNetworkSuccess() {
  connection.failures = 0
  if (connection.offline && navigator.onLine) markOnline()
}

export function installConnectionListeners() {
  window.addEventListener('offline', goOffline)
  window.addEventListener('online', () => {
    // A successful ping is required before "Back online."
    ping()
  })
  if (!navigator.onLine) goOffline()
}
