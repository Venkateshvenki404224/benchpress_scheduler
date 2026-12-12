// inertOutside: while a modal list is open, the page around it is `inert`, not only aria-hidden (T56-13).
// Reka's Select hides everything outside its open list from assistive technology (aria-hidden on the siblings of the
// list's ancestors, the `aria-hidden` package Reka uses), and its list keeps keyboard focus (Tab does nothing while
// it is open). The links and buttons of the page still count as focusable though, and an aria-hidden region that
// holds focusable elements fails WCAG 4.1.2 (axe rule aria-hidden-focus:
// https://dequeuniversity.com/rules/axe/4.10/aria-hidden-focus). `inert` takes them out of focus, out of the
// accessibility tree and out of pointer hit testing in one attribute
// (https://html.spec.whatwg.org/multipage/interaction.html#the-inert-attribute), which is what the APG asks of
// content outside a modal surface (https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/).
//
// The same elements Reka hides get `inert`: walking up from the open list to <body>, every sibling of every ancestor
// that does not hold the list. Counted per element, so two open lists (a select inside a dialog) undo in any order,
// and an element that was inert before is left as it was. Only for surfaces that keep focus inside themselves (the
// Select list); never for a combobox, whose text field must stay usable.
//
//   const open = ref(false); const content = ref()          // ref="content" on SelectContent
//   inertOutsideWhileOpen(() => open.value, () => content.value)
//
// Closing removes `inert` at once (a sync watcher on `open`), before Reka moves focus back to the trigger, which
// would otherwise be refused by an inert ancestor.
import { nextTick, onBeforeUnmount, watch } from 'vue'

const counts = new WeakMap<Element, number>()
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'LINK', 'META', 'NOSCRIPT'])

function elementOf(target: unknown): HTMLElement | null {
  if (typeof HTMLElement === 'undefined' || !target) return null
  if (target instanceof HTMLElement) return target
  const el = (target as { $el?: unknown }).$el
  return el instanceof HTMLElement ? el : null
}

/** Makes every element outside `target` (up to <body>) inert. Returns the undo. */
export function inertOthers(target: HTMLElement): () => void {
  const body = target.ownerDocument.body
  const done: Element[] = []
  let node: Element = target
  while (node !== body && node.parentElement) {
    const parent: Element = node.parentElement
    for (const sib of Array.from(parent.children)) {
      if (sib === node || SKIP.has(sib.tagName) || sib.contains(target)) continue
      const n = counts.get(sib) ?? 0
      if (n === 0) {
        if (sib.hasAttribute('inert')) continue // someone else's: leave it alone
        sib.setAttribute('inert', '')
      }
      counts.set(sib, n + 1)
      done.push(sib)
    }
    node = parent
  }
  let undone = false
  return () => {
    if (undone) return
    undone = true
    for (const el of done) {
      const n = (counts.get(el) ?? 1) - 1
      counts.set(el, n)
      if (n <= 0) {
        counts.delete(el)
        el.removeAttribute('inert')
      }
    }
  }
}

/** While `open()` is true, everything outside the content element is inert. */
export function inertOutsideWhileOpen(open: () => boolean, content: () => unknown): void {
  let undo: (() => void) | undefined
  let turn = 0
  const release = () => {
    undo?.()
    undo = undefined
  }
  watch(
    open,
    async (isOpen) => {
      const mine = ++turn
      release()
      if (!isOpen) return
      // Reka mounts the list's element a tick or a frame after `open` (some parts load lazily): wait for it.
      for (let i = 0; i < 30 && mine === turn; i++) {
        await nextTick()
        const el = elementOf(content())
        if (el?.isConnected) {
          if (mine === turn && open()) undo = inertOthers(el)
          return
        }
        await new Promise((r) => setTimeout(r, 16))
      }
    },
    { flush: 'sync' },
  )
  onBeforeUnmount(() => {
    turn++
    release()
  })
}
