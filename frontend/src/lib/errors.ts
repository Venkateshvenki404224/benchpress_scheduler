// Readable error text for the shared error pattern. Works with ApiError (api.ts) and frappe-ui errors.
import { __ } from '@/i18n'

function strip(html: string): string {
  // DOMParser builds an inert document: nothing in `html` runs or loads (a detached div's innerHTML would fire <img onerror>)
  return (new DOMParser().parseFromString(html, 'text/html').body.textContent || '').trim()
}

export function errorCode(error: any): string | null {
  return error?.code || (error?.title && /^[A-Z_]+$/.test(error.title) ? error.title : null)
}

export function errorMessage(error: any): string {
  if (!error) return __('Something went wrong. Try again.')
  if (error.name === 'TypeError') return __('Could not reach the server. Check the connection and try again.')
  if (error.status === 403 || error.exc_type === 'PermissionError') return __('Not allowed for your role.')
  if (error.status === 429 || error.exc_type === 'RateLimitExceededError') return __('Too many requests. Wait a moment and try again.')
  const msg = Array.isArray(error.messages) && error.messages.length ? error.messages[0] : error.message
  const text = typeof msg === 'string' ? strip(msg) : ''
  if (!text || text.startsWith('/api/')) return __('Something went wrong. Try again.')
  return text
}
