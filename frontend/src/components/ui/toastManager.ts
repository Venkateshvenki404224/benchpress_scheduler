// The one toast manager of the app (Reka createToastManager, https://reka-ui.com/docs/components/toast). It lives in
// the kit because only src/components/ui imports reka-ui (plan 40 section 8.4 rule 2). Screens never use it directly:
// they call toast.success/error/info/warning(message) from '@/lib/toast'. UiProvider hands it to Reka's
// ToastProvider and UiToaster renders its toasts. Toasts added before UiProvider mounts wait in the manager's queue
// and are shown when it mounts (vitest: __tests__/wave0a/UiToaster.vitest.ts).
import { createToastManager } from 'reka-ui'

export const toastManager = createToastManager()

/** What a toast says about the result. Errors and warnings need the user: they are announced at once and stay. */
export type ToastStatus = 'success' | 'error' | 'info' | 'warning'

/** Success and info close on their own after this many ms (Reka's default, said here so it is one number). */
export const TOAST_DURATION = 5000

export interface ToastOptions {
  /** A toast with the same id replaces the open one and restarts its timer. Default: status plus message, so the
   *  same message raised twice shows once. */
  id?: string
  /** Override the close time in ms. `Infinity` keeps the toast until the user closes it. */
  duration?: number
}

export function addToast(status: ToastStatus, message: string, options: ToastOptions = {}): string {
  const foreground = status === 'error' || status === 'warning'
  return toastManager.add({
    id: options.id ?? `${status}:${message}`,
    description: message,
    status,
    // WCAG 4.1.3: foreground = aria-live assertive, background = polite (Reka's announcer).
    type: foreground ? 'foreground' : 'background',
    duration: options.duration ?? (foreground ? Number.POSITIVE_INFINITY : TOAST_DURATION),
  })
}
