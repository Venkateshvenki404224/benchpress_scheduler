// Translate helper. Every user-facing string in the SPA goes through __() (R-LOC-02), in scripts and in templates
// (installed as a global: {{ __('Save') }}).
//   __('Save')                      -> 'Save'
//   __('Hello {0}, {1}', [name, x]) -> placeholders {0}, {1} ... are replaced in order
// Translations come from the dictionary Frappe puts on the page (window.__messages), else the text itself is shown.
import type { App } from 'vue'

export function __(text: string, args?: unknown[]): string {
  const dict = (typeof window !== 'undefined' && window.__messages) || {}
  let out = Object.prototype.hasOwnProperty.call(dict, text) ? dict[text] : text
  if (args && args.length) out = out.replace(/\{(\d+)\}/g, (m, i) => (args[Number(i)] === undefined ? m : String(args[Number(i)])))
  return out
}

export function installI18n(app: App): void {
  app.config.globalProperties.__ = __
}
