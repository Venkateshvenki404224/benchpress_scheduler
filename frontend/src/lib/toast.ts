// Toasts (plan 40 D-05, 31 D2): Reka Toast behind the same API as before.
//   import { toast } from '@/lib/toast'
//   toast.success(__('Branding saved'))   toast.error(errorMessage(e))
// - error and warning: foreground. Announced at once (aria-live assertive) and never closed on their own: the user
//   closes them (close button, Escape, or F8 then Tab to reach them).
// - success and info: background. Announced politely and closed after 5 s (paused while hovered or focused).
// Each toast carries data-toast-status="<status>" (qa reads it, plan 40 section 10.2 C1). UiToaster (App.vue) draws
// them; a toast raised before it mounts is kept and shown when it does. Messages are plain text: server msgprint()
// text goes through plainText() first.
import { addToast, toastManager, type ToastOptions } from '@/components/ui/toastManager'

export type { ToastOptions }

export const toast = {
  success: (message: string, options?: ToastOptions) => addToast('success', message, options),
  info: (message: string, options?: ToastOptions) => addToast('info', message, options),
  warning: (message: string, options?: ToastOptions) => addToast('warning', message, options),
  error: (message: string, options?: ToastOptions) => addToast('error', message, options),
  /** Close one toast by the id the call returned, or every toast. */
  dismiss: (id?: string) => toastManager.close(id),
}

/** Text of an HTML fragment (server messages may carry <b>, <br> ...). */
export function plainText(html: string): string {
  // inert parse (DOMParser): a detached div's innerHTML would still fire <img onerror>
  return (new DOMParser().parseFromString(html, 'text/html').body.textContent || '').trim()
}
