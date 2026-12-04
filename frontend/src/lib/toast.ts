// Toasts: vue-sonner directly (the library frappe-ui's toast wraps). <UiToaster /> (App.vue) renders them.
//   import { toast } from '@/lib/toast'
// Messages are plain text; server msgprint() text is stripped of tags before it gets here.
import { toast as sonner } from 'vue-sonner'

export const toast = sonner

/** Text of an HTML fragment (server messages may carry <b>, <br> ...). */
export function plainText(html: string): string {
  // inert parse (DOMParser): a detached div's innerHTML would still fire <img onerror>
  return (new DOMParser().parseFromString(html, 'text/html').body.textContent || '').trim()
}
