// Small helpers shared by the public pages (owner fe2): embed detection, robots meta, location and kind words,
// safe colours and URLs. No secrets, no host data.
import { onBeforeUnmount, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { boot } from '@/boot'
import { __ } from '@/i18n'

export const SLUG_RE = /^[a-z0-9-]{1,80}$/

/** True for /book/e/... (route meta) or when the shell was served with ?embed=1. */
export function useIsEmbed(): boolean {
  const route = useRoute()
  return route.meta.embed === true || boot.embed === true
}

/** Adds <meta name="robots" content="noindex"> while `flag()` is true; removes it when the page goes away. */
export function useNoindex(flag: () => boolean): void {
  let tag: HTMLMetaElement | null = null
  const drop = () => {
    tag?.remove()
    tag = null
  }
  watchEffect(() => {
    if (!flag()) return drop()
    if (tag) return
    tag = document.createElement('meta')
    tag.name = 'robots'
    tag.content = 'noindex'
    tag.dataset.guest = '1'
    document.head.appendChild(tag)
  })
  onBeforeUnmount(drop)
}

// readableOn() was removed in close-out (T-30/T-51): no page called it since T-31, and the text on a tenant colour
// is brand.js brandPalette's `fg` (tested for 4.5:1 on every vector in design/__tests__/brand-vectors.vitest.ts).

/** A colour the server sent, or '' when it is not a #rrggbb value (never put unchecked text into a style). */
export function safeColor(value: unknown): string {
  return typeof value === 'string' && /^#[0-9a-fA-F]{6}$/.test(value) ? value : ''
}

/** Only same-site paths and http(s) addresses may be used as an image or link. */
export function safeUrl(value: unknown): string {
  if (typeof value !== 'string') return ''
  const v = value.trim()
  if (v.startsWith('/') && !v.startsWith('//')) return v
  return /^https?:\/\//i.test(v) ? v : ''
}

export function locationLabel(type: string | undefined): string {
  switch ((type || '').toLowerCase()) {
    case 'jitsi':
      return __('Jitsi video')
    case 'google meet':
    case 'google_meet':
      return __('Google Meet')
    case 'zoom':
      return __('Zoom')
    case 'teams':
    case 'microsoft teams':
      return __('Microsoft Teams')
    case 'custom link':
    case 'custom':
      return __('Video link')
    case 'phone':
      return __('Phone call')
    case 'in person':
    case 'in_person':
      return __('In person')
    default:
      return type || ''
  }
}

/** The event type's kind in plain words; '' for one-on-one (the usual case says nothing). */
export function kindLabel(kind: string | undefined): string {
  switch ((kind || '').toLowerCase()) {
    case '':
    case 'one-on-one':
      return ''
    case 'group':
      return __('Group')
    // 53-design-review-r2 §6: the invitee reads what the meeting is, not the admin's setting (which can also be
    // Load balancing or a rule's pick).
    case 'round robin':
      return __('With one of the team')
    case 'collective':
      return __('With the whole team')
    default:
      return kind || ''
  }
}

export function initials(name: string): string {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  return ((parts[0][0] || '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
}
