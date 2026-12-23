// Translate helper. Every user-facing string in the SPA goes through __() (R-LOC-02), in scripts and in templates
// (installed as a global: {{ __('Save') }}).
//   __('Save')                      -> 'Save'
//   __('Hello {0}, {1}', [name, x]) -> placeholders {0}, {1} ... are replaced in order
//   __('Book', null, 'verb')        -> a context, as in Frappe's own __(message, replace, context)
// Translations come from the dictionary the server puts on the page (window.__messages): 'text:context' first,
// then 'text', else the text itself is shown.
import type { App } from 'vue'
import { boot } from './boot'

export function __(text: string, args?: unknown[] | null, context?: string): string {
  const dict = (typeof window !== 'undefined' && window.__messages) || {}
  const lookup = (key: string) => (Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : '')
  const out = (context && lookup(`${text}:${context}`)) || lookup(text) || text
  return args && args.length ? fill(out, args) : out
}

const fill = (text: string, args: unknown[]) => text.replace(/\{(\d+)\}/g, (m, i) => (args[Number(i)] === undefined ? m : String(args[Number(i)])))

/** A count with its noun in the right form. Both forms are full sentences, translated at the call so that Frappe's
 * extractor reads them; {0} is the count.
 *    plural(1, __('{0} booking'), __('{0} bookings'))          -> '1 booking'
 *    plural(3, __('{0} booking'), __('{0} bookings'), '3,000') -> '3,000 bookings' (optional display text for {0}) */
export function plural(n: number, one: string, many: string, shown?: string | number, args: unknown[] = []): string {
  return fill(n === 1 ? one : many, [shown ?? n, ...args])
}

const localeOf = (tag: string) => {
  try {
    return new Intl.Locale(tag.replace(/_/g, '-'))
  } catch {
    return undefined
  }
}

/** The locale to give Intl for what people read. Undefined on an English page: the browser's own format is kept.
 * Else the browser's locale when it is the page's language (page de, browser de-AT: de-AT), else the page's, with the
 * Gregorian calendar and Latin digits: 'de-AT-u-ca-gregory-nu-latn'. */
export function pageLocale(): string | undefined {
  const page = localeOf(boot.lang || 'en')
  if (!page || page.language === 'en') return undefined
  const own = localeOf((typeof navigator !== 'undefined' && navigator.language) || '')
  // the same script too: a zh-TW page in a zh-CN browser stays in traditional characters
  const locale = own?.language === page.language && own.maximize().script === page.maximize().script ? own : page
  // The calendar grid and plain counts are always Gregorian and in Latin digits: Thai (Buddhist years) or Persian
  // (own calendar and digits) would otherwise show two years or two kinds of digits on one screen.
  return new Intl.Locale(locale, { calendar: 'gregory', numberingSystem: 'latn' }).toString()
}

export function installI18n(app: App): void {
  app.config.globalProperties.__ = __
}
