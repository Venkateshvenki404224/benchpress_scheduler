// Install offer for the host app. Chrome and Edge fire `beforeinstallprompt` once the manifest qualifies (only on
// /scheduler, never on /book). The event is kept so the user menu can show "Install app" and call prompt() on a click.
// Hidden when the app already runs as an installed window (display-mode: standalone) or after `appinstalled`.
import { reactive } from 'vue'

interface InstallEvent extends Event {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

let deferred: InstallEvent | null = null

export const pwa = reactive({
  /** The browser offers to install the app right now. */
  canInstall: false,
  /** Running inside the installed window. */
  standalone: false,
})

function isStandalone(): boolean {
  try {
    return window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone === true
  } catch {
    return false
  }
}

export function installPwa(): void {
  pwa.standalone = isStandalone()
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault()
    deferred = e as InstallEvent
    pwa.canInstall = !pwa.standalone
  })
  window.addEventListener('appinstalled', () => {
    deferred = null
    pwa.canInstall = false
    pwa.standalone = true
  })
}

/** Show the browser's install dialog. The offer is spent after one prompt. */
export async function promptInstall(): Promise<void> {
  const event = deferred
  if (!event) return
  deferred = null
  pwa.canInstall = false
  await event.prompt()
  await event.userChoice.catch(() => null)
}
