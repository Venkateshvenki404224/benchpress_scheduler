// Open popup registry (31 section 2.5.5 item 3, REQ RK-12; plan 40 T-17).
//
// In an embed the booking page sits in an iframe whose height GuestShell posts to the customer's page
// ('benchpress:resize'). A popup (select list, zone combobox, popover, menu, tooltip) that opens near the bottom of the
// frame would be cut off, because it is not part of the measured root's height. Every popper wrapper in this folder
// registers its content element here while it is open; GuestShell posts max(root bottom, popupsBottom()) and watches
// `openPopups` so the frame grows while a popup is open and shrinks back when it closes.
//
//   // in a popper wrapper (UiSelect, UiCombobox, UiPopover, UiMenu, UiTooltip):
//   const content = ref()                     // ref on the Reka *Content part
//   trackPopup(() => content.value)           // registers while the element exists, removes it on close or unmount
//
//   // in GuestShell:
//   watch(() => openPopups.size, postHeight)  // and in postHeight: Math.max(rootBottom, popupsBottom())
//
// No DOM is created here and nothing is imported from reka-ui: it is plain state that the kit shares.
import { onScopeDispose, shallowReactive, watch } from 'vue'
import type { ComponentPublicInstance } from 'vue'

/** The popup elements that are open now. Reactive: `openPopups.size` and iteration are tracked. */
export const openPopups: Set<HTMLElement> = shallowReactive(new Set<HTMLElement>())

/** Adds an open popup element. Returns the function that removes it again. */
export function registerPopup(el: HTMLElement): () => void {
  openPopups.add(el)
  return () => unregisterPopup(el)
}

export function unregisterPopup(el: HTMLElement): void {
  openPopups.delete(el)
}

type Target = HTMLElement | ComponentPublicInstance | null | undefined

function toElement(t: Target): HTMLElement | null {
  if (!t) return null
  if (typeof HTMLElement !== 'undefined' && t instanceof HTMLElement) return t
  const el = (t as ComponentPublicInstance).$el as unknown
  return typeof HTMLElement !== 'undefined' && el instanceof HTMLElement ? el : null
}

/**
 * Keeps the element returned by `source` registered while it exists: a Reka *Content part is only in the DOM while
 * the popup is open, so a ref on it is enough. Call it in a component's setup; the entry is removed when the source
 * changes, when it returns nothing and when the component unmounts.
 */
export function trackPopup(source: () => Target): void {
  let current: HTMLElement | null = null
  const stop = watch(
    () => toElement(source()),
    (el) => {
      if (el === current) return
      if (current) unregisterPopup(current)
      current = el
      if (el) registerPopup(el)
    },
    { immediate: true, flush: 'post' },
  )
  onScopeDispose(() => {
    stop()
    if (current) unregisterPopup(current)
    current = null
  })
}

/**
 * The lowest bottom edge, in px from the top of the document, of the open popups that are still in the page;
 * 0 when none is open. GuestShell compares it with the bottom of its own root.
 */
export function popupsBottom(): number {
  let lowest = 0
  const scrollY = typeof window !== 'undefined' ? window.scrollY || 0 : 0
  for (const el of openPopups) {
    if (!el.isConnected) continue
    const r = el.getBoundingClientRect()
    lowest = Math.max(lowest, r.bottom + scrollY)
  }
  return Math.ceil(lowest)
}
