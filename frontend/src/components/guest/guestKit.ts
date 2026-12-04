// Small helpers shared by the public pages (owner fe2): embed detection, robots meta, readable text on a colour,
// location words, safe URLs. No secrets, no host data.
import { onBeforeUnmount, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { boot } from '@/boot'
import { __ } from '@/i18n'
import { contrast, hexToRgb } from '@/design/brand.js'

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

const DARK = '#0E1726'
const LIGHT = '#FFFFFF'

/** Text colour for a label on `hex`: white or near-black, whichever reaches 4.5:1 (one always does). */
export function readableOn(hex: string): string {
  if (!hexToRgb(hex)) return LIGHT
  return contrast(LIGHT, hex) >= contrast(DARK, hex) ? LIGHT : DARK
}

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

export function initials(name: string): string {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  return ((parts[0][0] || '') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
}
