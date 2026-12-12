import { onBeforeUnmount, ref } from 'vue'

// Copy text, with the textarea fallback for non-secure pages. Returns false when both fail (the caller says so).
export async function copyText(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // fall through to the textarea
  }
  const ta = document.createElement('textarea')
  ta.value = text
  ta.setAttribute('readonly', '')
  ta.style.position = 'fixed'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  let ok = false
  try {
    ok = document.execCommand('copy')
  } catch {
    ok = false
  }
  ta.remove()
  return ok
}

export const absoluteUrl = (path: string) => (/^https?:\/\//.test(path) ? path : window.location.origin + path)

/**
 * One Copy button's result (44-ux-spec.md section 6.18): `copied` is true for 4 s after a copy, so the button can read
 * "Link copied" or "Code copied"; `failed` is true when the clipboard is blocked, and the element given to copy() is
 * then selected so the person can copy it themselves. No toast.
 */
export function useCopy() {
  const copied = ref(false)
  const failed = ref(false)
  let timer: number | undefined
  async function copy(text: string, select?: HTMLElement | null) {
    window.clearTimeout(timer)
    failed.value = false
    if (await copyText(text)) {
      copied.value = true
      timer = window.setTimeout(() => (copied.value = false), 4000)
      return true
    }
    copied.value = false
    failed.value = true
    if (select instanceof HTMLInputElement || select instanceof HTMLTextAreaElement) {
      select.focus()
      select.select()
    } else if (select) window.getSelection()?.selectAllChildren(select)
    return false
  }
  onBeforeUnmount(() => window.clearTimeout(timer))
  return { copied, failed, copy }
}
