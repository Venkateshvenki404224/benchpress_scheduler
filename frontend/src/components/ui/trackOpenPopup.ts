// trackOpenPopup: the popper wrappers' bridge to the popup registry (popups.ts, 31 section 2.5.5 item 3; plan 40
// T-15). A Reka *Content component can stay mounted while closed (DropdownMenuContent, SelectContent ...), and its
// $el changes from a comment to the floating element without anything reactive changing, so a ref on it alone is not
// enough. This follows the wrapper's own `open` state instead: when it opens, it waits (a frame at a time, at most
// about half a second, since Reka 2.12 loads some content parts lazily) for the content's element to be in the page
// and registers that; when it closes, the entry is removed. Unmount removes it too (trackPopup).
//   const open = ref(false); const content = ref()          // ref="content" on the Reka *Content part
//   trackOpenPopup(() => open.value, () => content.value)
import { nextTick, shallowRef, watch } from 'vue'
import { trackPopup } from './popups'

function elementOf(target: unknown): HTMLElement | null {
  if (typeof HTMLElement === 'undefined' || !target) return null
  if (target instanceof HTMLElement) return target
  const el = (target as { $el?: unknown }).$el
  return el instanceof HTMLElement ? el : null
}

export function trackOpenPopup(open: () => boolean, content: () => unknown): void {
  const el = shallowRef<HTMLElement | null>(null)
  let turn = 0
  watch(
    open,
    async (isOpen) => {
      const mine = ++turn
      if (!isOpen) {
        el.value = null
        return
      }
      for (let i = 0; i < 30 && mine === turn; i++) {
        await nextTick()
        const found = elementOf(content())
        if (found?.isConnected) {
          if (mine === turn) el.value = found
          return
        }
        await new Promise((r) => setTimeout(r, 16))
      }
    },
    { immediate: true },
  )
  trackPopup(() => el.value)
}
