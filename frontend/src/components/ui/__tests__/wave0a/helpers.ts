// Small helpers for the wave 0a kit vitests (jsdom). Reka 2.12 loads some content parts lazily, so a part may render
// one task after the state change: wait for it instead of a fixed number of ticks.
export async function until<T>(get: () => T | null | undefined | false, ms = 1000): Promise<T> {
  const end = Date.now() + ms
  for (;;) {
    const v = get()
    if (v) return v as T
    if (Date.now() > end) throw new Error('until: timed out')
    await new Promise((r) => setTimeout(r, 10))
  }
}

export const tick = (ms = 20) => new Promise((r) => setTimeout(r, ms))

export function press(key: string, target: EventTarget = document.activeElement || document.body, init: KeyboardEventInit = {}) {
  target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init }))
}

export const q = <T extends Element = HTMLElement>(sel: string) => document.body.querySelector<T>(sel)
