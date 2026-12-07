// Messages from an embedded booking page go to the origin of the page that frames it, never to '*' (SEC-08).
// The parent's origin comes from location.ancestorOrigins (Chromium, Safari) or, elsewhere, from document.referrer
// (embed.js sets referrerpolicy="strict-origin-when-cross-origin" on the frame, so the referrer is at least the
// parent's origin). postMessage with a target origin only delivers when the parent really has that origin, so a
// wrong guess sends nothing rather than leaking the message. Not framed, or no origin known: nothing is sent.

export function parentOrigin(win: Window = window): string | null {
  if (win.parent === win) return null
  const ancestors = (win.location as Location & { ancestorOrigins?: DOMStringList }).ancestorOrigins
  if (ancestors && ancestors.length && ancestors[0] && ancestors[0] !== 'null') return ancestors[0]
  try {
    const ref = win.document.referrer
    if (ref) {
      const origin = new URL(ref).origin
      if (origin && origin !== 'null') return origin
    }
  } catch {
    // an unreadable referrer: no origin
  }
  return null
}

export function postToParent(message: Record<string, unknown>, win: Window = window): boolean {
  const origin = parentOrigin(win)
  if (!origin) return false
  win.parent.postMessage(message, origin)
  return true
}
