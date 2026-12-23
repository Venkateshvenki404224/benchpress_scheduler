// @vitest-environment jsdom
// Issue #27, PR 3: pageLocale() is the locale every displayed date, time, number and list is written in.
// undefined means "the browser's own", which an English page keeps.
import { afterEach, describe, expect, it, vi } from 'vitest'

afterEach(() => {
  vi.restoreAllMocks()
  delete (window as any).sched_boot
})

async function pageLocale(lang: string | undefined, browser: string | undefined) {
  vi.resetModules()
  ;(window as any).sched_boot = { lang }
  document.documentElement.lang = lang || 'en' // as main.ts does
  vi.spyOn(navigator, 'language', 'get').mockReturnValue(browser as string)
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue(browser ? [browser] : [])
  return (await import('@/i18n')).pageLocale()
}

/** The language, script and region of a tag, without its -u- extensions. */
const base = (tag: string | undefined) => new Intl.Locale(tag!).baseName

/** What Intl does with the tag: the calendar and the digits of dates and of plain numbers. */
function writes(tag: string | undefined) {
  const dates = new Intl.DateTimeFormat(tag).resolvedOptions()
  return { calendar: dates.calendar, dateDigits: dates.numberingSystem, digits: new Intl.NumberFormat(tag).resolvedOptions().numberingSystem }
}
const GREGORIAN_LATIN = { calendar: 'gregory', dateDigits: 'latn', digits: 'latn' }

describe('pageLocale()', () => {
  it.each([
    ['en', 'en-US'],
    ['en', 'en-GB'],
    ['en', 'de-DE'],
    ['en-GB', 'de-DE'],
    ['en-US', 'fr'],
    ['en_GB', 'de-DE'],
  ])('is undefined on an English page (%s) in a %s browser', async (lang, browser) => {
    expect(await pageLocale(lang, browser)).toBeUndefined()
  })

  it.each([
    ['de', 'de', 'de'],
    ['de', 'de-AT', 'de-AT'], // same language: the browser's region
    ['de', 'de_AT', 'de-AT'],
    ['de', 'en-US', 'de'], // another language: the page's
    ['de', 'fr-CH', 'de'],
    ['pt_BR', 'en-US', 'pt-BR'], // Frappe's spelling
    ['pt-BR', 'en-US', 'pt-BR'],
    ['pt_BR', 'pt-PT', 'pt-PT'],
    // the same script as well as the same language: traditional characters are not swapped for simplified ones
    ['zh', 'zh-CN', 'zh-CN'],
    ['zh', 'zh-TW', 'zh'],
    ['zh-TW', 'zh-CN', 'zh-TW'],
    ['zh_TW', 'zh-CN', 'zh-TW'],
    ['zh-TW', 'zh-HK', 'zh-HK'],
    ['fa', 'en-US', 'fa'],
    ['th', 'en-US', 'th'],
    ['ar', 'ar-EG', 'ar-EG'],
    ['ar-SA', 'en-US', 'ar-SA'],
    ['ar', 'ar-SA-u-ca-islamic-umalqura-nu-arab', 'ar-SA'],
    // "est" (Estonian, three letters) starts with "es": whole languages are compared, not prefixes
    ['es', 'est-EE', 'es'],
  ])('a %s page in a %s browser gives %s, Gregorian and in Latin digits', async (lang, browser, expected) => {
    const got = await pageLocale(lang, browser)
    expect(base(got)).toBe(expected)
    expect(writes(got)).toEqual(GREGORIAN_LATIN)
  })

  it.each([
    ['de', 'not a locale!'],
    ['de', 'x'],
    ['de', ''],
    ['de', undefined],
  ])('a %s page with a browser language of %j gives the page language', async (lang, browser) => {
    const got = await pageLocale(lang, browser)
    expect(base(got)).toBe('de')
    expect(writes(got)).toEqual(GREGORIAN_LATIN)
  })

  it.each(['not a locale!', 'x', '123', 'de-!!'])('a page language of %j never makes Intl throw', async (lang) => {
    const got = await pageLocale(lang, 'en-US')
    expect(() => new Intl.DateTimeFormat(got)).not.toThrow()
    expect(() => new Intl.NumberFormat(got)).not.toThrow()
    expect(() => new Intl.ListFormat(got)).not.toThrow()
  })

  it.each(['', undefined])('a page without a language (%j) is an English page', async (lang) => {
    expect(await pageLocale(lang, 'de-DE')).toBeUndefined()
  })
})
