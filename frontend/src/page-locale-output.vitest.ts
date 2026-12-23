// @vitest-environment jsdom
// Issue #27, PR 3: what people read follows the page language; an English page keeps what it showed before.
//
// The machine's own language must not decide any of this, so each case plays a browser: navigator.language and every
// Intl call that names no locale get the language of the case, as they would in that browser. Time zones are always
// given. The English expectations were captured by running these same calls on develop (aa1c2ce), before the change;
// U+202F (narrow no-break space), U+2009 (thin space) and U+00A0 are written as escapes.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

const get = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: unknown[]) => get(...a), post: vi.fn() } }))

const INSTANT = '2027-01-15T14:30:00Z' // a Friday; 15:30 in Berlin
const LATER = '2027-01-15T15:00:00Z'
const ZONE = 'Europe/Berlin'

const realIntl = { ...Object.fromEntries(['DateTimeFormat', 'NumberFormat', 'ListFormat', 'RelativeTimeFormat', 'PluralRules', 'Collator'].map((n) => [n, (Intl as any)[n]])) }
const realMethods: [any, string, any][] = [
  [Number.prototype, 'toLocaleString', Number.prototype.toLocaleString],
  [Date.prototype, 'toLocaleString', Date.prototype.toLocaleString],
  [Date.prototype, 'toLocaleDateString', Date.prototype.toLocaleDateString],
  [Date.prototype, 'toLocaleTimeString', Date.prototype.toLocaleTimeString],
]

function playBrowser(language: string) {
  const or = (locale: unknown) => (locale === undefined || (Array.isArray(locale) && !locale.length) ? language : locale)
  for (const [name, Real] of Object.entries(realIntl) as [string, any][]) {
    ;(Intl as any)[name] = new Proxy(Real, {
      construct: (T, [locale, options]) => new T(or(locale), options),
      apply: (T, self, [locale, options]) => Reflect.apply(T, self, [or(locale), options]),
    })
  }
  for (const [proto, name, real] of realMethods) {
    proto[name] = function (this: unknown, locale?: unknown, options?: unknown) {
      return real.call(this, or(locale), options)
    }
  }
  vi.spyOn(navigator, 'language', 'get').mockReturnValue(language)
  vi.spyOn(navigator, 'languages', 'get').mockReturnValue([language])
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2027-01-05T12:00:00Z'))
  get.mockReset()
  get.mockResolvedValue({ rule_text: '', rows: [{ host: 'H1', display_name: 'Demo Host', confirmed: 12345 }] })
})
afterEach(() => {
  Object.assign(Intl, realIntl)
  for (const [proto, name, real] of realMethods) proto[name] = real
  vi.restoreAllMocks()
  vi.useRealTimers()
  delete (window as any).sched_boot
  document.documentElement.lang = ''
  document.body.innerHTML = ''
})

/** A fresh app for one page language in one browser: what boot.ts and main.ts set up, then the modules. */
async function page(lang: string, browser: string) {
  vi.resetModules()
  playBrowser(browser)
  ;(window as any).sched_boot = { lang }
  document.documentElement.lang = lang
  const { session } = await import('@/stores/session')
  session.host = { slug: 'h', display_name: 'H', timezone: ZONE, time_format: '12h' } as any
  return { session }
}

async function hostTimes(lang: string, browser: string) {
  const { session } = await page(lang, browser)
  const when = await import('@/lib/when')
  const out = {
    dayLabel: when.dayLabel(INSTANT),
    dayLong: when.dayLong(INSTANT),
    dateTime: when.dateTime(INSTANT),
    range12: when.timeRange(INSTANT, LATER),
    zoneLabel: when.zoneLabel(),
    range24: '',
  }
  session.host!.time_format = '24h'
  out.range24 = when.timeRange(INSTANT, LATER)
  return out
}

async function guestTimes(lang: string, browser: string) {
  await page(lang, browser)
  const { createBookingStore } = await import('@/stores/booking')
  const store = createBookingStore('demo/intro')
  store.tz = ZONE
  store.hour12 = true
  const slot12 = store.slotLabel(INSTANT)
  store.hour12 = false
  return { slot12, slot24: store.slotLabel(INSTANT) }
}

async function guestDates(lang: string, browser: string) {
  await page(lang, browser)
  const Confirmation = (await import('@/components/guest/Confirmation.vue')).default
  const SlotList = (await import('@/components/guest/SlotList.vue')).default
  const booking = { uid: 'u', status: 'Confirmed', event_title: 'Intro', start: INSTANT, end: LATER, hosts: [], location_type: '' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { render: () => null } }] })
  await router.push('/')
  const confirmed = (hour12: boolean) => mount(Confirmation, { props: { booking: booking as any, tz: ZONE, hour12, mode: 'manage' }, global: { plugins: [router] } })
  const c = confirmed(false)
  const c12 = confirmed(true)
  const s = mount(SlotList, { props: { date: '2027-01-15', slots: [], tz: ZONE, hour12: false, label: (x: string) => x } })
  const out = {
    confirmation: c.get('[data-testid=conf-when]').text(),
    confirmation12: c12.get('[data-testid=conf-when]').text(),
    slotHeading: s.get('h2').text(),
  }
  c12.unmount()
  c.unmount()
  s.unmount()
  return out
}

async function numbersAndLists(lang: string, browser: string) {
  await page(lang, browser)
  const TeamCounts = (await import('@/components/host/TeamCounts.vue')).default
  const summary = await import('@/components/host/assignment/summary')
  const { relativeTime } = await import('@/components/host/integrations/state')
  const { joinWords } = await import('@/components/host/signin/guard')
  const w = mount(TeamCounts, { props: { team: 'T1' } })
  await flushPromises()
  const out = {
    count: w.get('[data-testid=count-H1] td:last-child span').text(),
    days: summary.daysText(['Monday', 'Tuesday', 'Wednesday', 'Friday']),
    longDay: summary.weekdayName(0, 'long'),
    either: summary.whoText('Load Balancing', ['Lena', 'Asha']),
    types: summary.typesText(['Demo', 'Support']),
    ago: relativeTime('2027-01-04T12:00:00Z'),
    words: joinWords(['Google', 'LDAP']),
  }
  w.unmount()
  return out
}

async function calendar(lang: string, browser: string) {
  await page(lang, browser)
  const UiCalendar = (await import('@/components/ui/UiCalendar.vue')).default
  const w = mount(UiCalendar, { attachTo: document.body, props: { month: '2027-01', timeZone: 'UTC', weekStartsOn: 1 } })
  await flushPromises()
  const read = () => ({
    heading: w.get('[data-reka-calendar-heading], .ui-calendar .truncate').text(),
    day: w.get('[data-value="2027-01-15"]').attributes('aria-label'),
    initials: w.findAll('th').map((th) => th.get('[aria-hidden="true"]').text()).join(' '),
    weekdays: w.findAll('th').map((th) => th.get('.sr-only').text()).join(' '),
  })
  const out = { ...read(), announced: '' }
  await w.get('[aria-label="Previous month"]').trigger('click')
  await flushPromises()
  out.announced = w.get('[data-testid="calendar-month-live"]').text()
  w.unmount()
  return out
}

const kpi = (value: number, previous: number) => ({ value, previous })
const REPORT = {
  scope: 'admin',
  period: { preset: 'this_month', from: '2027-01-01', to: '2027-01-04', days: 4, previous_from: '2026-12-28', previous_to: '2026-12-31', zone: 'Europe/Berlin' },
  kpis: {
    total: kpi(12345, 8230), held: kpi(6, 6), cancelled: kpi(2, 1), no_show: kpi(1, 0), pending: kpi(1, 0), declined: kpi(0, 0),
    cancel_rate: kpi(0.1667, 0.125), no_show_rate: kpi(0.05, 0),
  },
  grain: 'day',
  series: [{ date: '2027-01-01', count: 3, cancelled: 1 }],
  by_event_type: [],
  by_host: [],
  heatmap: Array.from({ length: 7 }, () => Array.from({ length: 24 }, () => 0)),
  export_limit: 100000,
}

/** A year, a day and slot times as one screen shows them: the calendar, the host's day label, DateFilter, SlotList. */
async function oneScreen(lang: string, browser: string) {
  await page(lang, browser)
  const UiCalendar = (await import('@/components/ui/UiCalendar.vue')).default
  const DateFilter = (await import('@/components/host/DateFilter.vue')).default
  const SlotList = (await import('@/components/guest/SlotList.vue')).default
  const { createBookingStore } = await import('@/stores/booking')
  const when = await import('@/lib/when')
  const store = createBookingStore('demo/intro')
  store.tz = ZONE
  store.hour12 = true
  const calendar = mount(UiCalendar, { attachTo: document.body, props: { month: '2027-01', timeZone: 'UTC', weekStartsOn: 1 } })
  const filter = mount(DateFilter, { props: { modelValue: '2027-01-15', label: 'From' } })
  const slots = mount(SlotList, { props: { date: '2027-01-15', slots: [{ start: INSTANT }, { start: LATER }], tz: ZONE, hour12: true, label: store.slotLabel } })
  await flushPromises()
  const out = {
    heading: calendar.get('[data-reka-calendar-heading], .ui-calendar .truncate').text(),
    cellName: calendar.get('[data-value="2027-01-15"]').attributes('aria-label')!,
    cells: calendar.findAll('[data-value^="2027-01"]:not([data-outside-view])').map((c) => c.text()),
    dayLabel: when.dayLong(INSTANT),
    filterButton: filter.get('[data-testid=date-From]').text(),
    slotHeading: slots.get('h2').text(),
    slotTimes: slots.findAll('[data-testid=slot]').map((b) => b.text()),
  }
  calendar.unmount()
  filter.unmount()
  slots.unmount()
  return out
}

/** Arabic-Indic and Persian digits. */
const OTHER_DIGITS = /[\u0660-\u0669\u06f0-\u06f9]/

/** The y axis of the bookings chart, bottom to top, for a largest bar of 5000. */
async function chartAxis(lang: string, browser: string) {
  await page(lang, browser)
  const BookingsChart = (await import('@/components/host/reports/BookingsChart.vue')).default
  const w = mount(BookingsChart, { props: { series: [{ date: '2027-01-01', count: 5000, cancelled: 0 }], grain: 'day' } })
  const out = w.findAll('text.bc-axis[text-anchor=end]').map((t) => t.text())
  w.unmount()
  return out
}

/** The report's figures: counts, rates (one decimal under 10%) and the change in words. */
async function reportFigures(lang: string, browser: string) {
  await page(lang, browser)
  get.mockImplementation((url: string) => Promise.resolve(url === 'reports.get_report' ? REPORT : { scope: 'admin', event_types: [], teams: [], hosts: [] }))
  const Reports = (await import('@/pages/host/Reports.vue')).default
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { render: () => null } }] })
  await router.push('/')
  const w = mount(Reports, { global: { plugins: [router] } })
  await flushPromises()
  const text = (id: string) => w.get(`[data-testid=${id}]`)
  const out = {
    total: text('kpi-total').get('[data-testid=kpi-value]').text(),
    totalChange: text('kpi-total').get('[data-testid=kpi-delta]').text(),
    cancelled: text('kpi-cancelled').findAll('dd')[1].text(),
    noShow: text('kpi-no-show').findAll('dd')[1].text(),
  }
  w.unmount()
  return out
}

// Captured on develop: an en-US, an en-GB and a de-DE browser on an English page. The same must still come out.
// relativeTime() and joinWords() read <html lang="en"> there, so they were English whatever the browser.
const ENGLISH = {
  'en-US': {
    hostTimes: {
      dayLabel: 'Fri, Jan 15, 2027', dayLong: 'Friday, January 15, 2027', dateTime: 'Fri, Jan 15, 2027, 3:30 PM GMT+1',
      range12: '3:30 to 4:00 PM', zoneLabel: 'Central European Standard Time (Europe/Berlin)', range24: '15:30 to 16:00',
    },
    guestTimes: { slot12: '3:30\u00a0pm', slot24: '15:30' },
    guestDates: {
      confirmation: 'Friday, January 15, 2027, 15:30 to 16:00, Europe/Berlin (GMT+1)',
      confirmation12: 'Friday, January 15, 2027, 3:30\u00a0pm to 4:00\u00a0pm, Europe/Berlin (GMT+1)',
      slotHeading: 'Times on Friday January 15',
    },
    numbersAndLists: { count: '12,345', days: 'Mon to Wed, Fri', longDay: 'Monday', either: 'Lena or Asha', types: 'Demo and Support', ago: 'yesterday', words: 'Google and LDAP' },
    reportFigures: { total: '12,345', totalChange: 'Up 50% vs previous', cancelled: '17% of bookings', noShow: '5.0% of meetings' },
    calendar: {
      heading: 'January 2027', day: 'Friday, January 15, 2027', initials: 'M T W T F S S',
      weekdays: 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday', announced: 'December 2026',
    },
  },
  'en-GB': {
    hostTimes: {
      dayLabel: 'Fri, 15 Jan 2027', dayLong: 'Friday, 15 January 2027', dateTime: 'Fri, 15 Jan 2027, 3:30 pm CET',
      range12: '3:30 to 4:00 pm', zoneLabel: 'Central European Standard Time (Europe/Berlin)', range24: '15:30 to 16:00',
    },
    guestTimes: { slot12: '3:30\u00a0pm', slot24: '15:30' },
    guestDates: {
      confirmation: 'Friday, 15 January 2027, 15:30 to 16:00, Europe/Berlin (GMT+1)',
      confirmation12: 'Friday, 15 January 2027, 3:30\u00a0pm to 4:00\u00a0pm, Europe/Berlin (GMT+1)',
      slotHeading: 'Times on Friday 15 January',
    },
    numbersAndLists: { count: '12,345', days: 'Mon to Wed, Fri', longDay: 'Monday', either: 'Lena or Asha', types: 'Demo and Support', ago: 'yesterday', words: 'Google and LDAP' },
    reportFigures: { total: '12,345', totalChange: 'Up 50% vs previous', cancelled: '17% of bookings', noShow: '5.0% of meetings' },
    calendar: {
      heading: 'January 2027', day: 'Friday, 15 January 2027', initials: 'M T W T F S S',
      weekdays: 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday', announced: 'December 2026',
    },
  },
  'de-DE': {
    hostTimes: {
      dayLabel: 'Fr., 15. Jan. 2027', dayLong: 'Freitag, 15. Januar 2027', dateTime: 'Fr., 15. Jan. 2027, 3:30 PM MEZ',
      range12: '3:30 to 4:00 PM', zoneLabel: 'Mitteleurop\u00e4ische Normalzeit (Europe/Berlin)', range24: '15:30 to 16:00',
    },
    guestTimes: { slot12: '3:30\u00a0pm', slot24: '15:30' },
    guestDates: {
      confirmation: 'Freitag, 15. Januar 2027, 15:30 to 16:00, Europe/Berlin (GMT+1)',
      confirmation12: 'Freitag, 15. Januar 2027, 3:30\u00a0pm to 4:00\u00a0pm, Europe/Berlin (GMT+1)',
      slotHeading: 'Times on Freitag 15. Januar',
    },
    numbersAndLists: { count: '12.345', days: 'Mo to Mi, Fr', longDay: 'Montag', either: 'Lena oder Asha', types: 'Demo und Support', ago: 'yesterday', words: 'Google and LDAP' },
    reportFigures: { total: '12.345', totalChange: 'Up 50% vs previous', cancelled: '17% of bookings', noShow: '5.0% of meetings' },
    calendar: {
      heading: 'Januar 2027', day: 'Freitag, 15. Januar 2027', initials: 'M D M D F S S',
      weekdays: 'Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag', announced: 'Dezember 2026',
    },
  },
}
type Browser = keyof typeof ENGLISH
const BROWSERS = Object.keys(ENGLISH) as Browser[]
const SURFACES = { hostTimes, guestTimes, guestDates, numbersAndLists, calendar, reportFigures }

describe('an English page shows what it showed before', () => {
  describe.each(BROWSERS)('in a %s browser', (browser) => {
    it.each(Object.keys(SURFACES) as (keyof typeof SURFACES)[])('%s', async (surface) => {
      expect(await SURFACES[surface]('en', browser)).toEqual(ENGLISH[browser][surface])
    })
  })
})

// No translations are loaded here, so the app's own words ("to", "Times on") stay English: only Intl's part changes.
describe('a German page in an en-US browser reads German', () => {
  it('host booking times (lib/when.ts)', async () => {
    expect(await hostTimes('de', 'en-US')).toEqual(ENGLISH['de-DE'].hostTimes)
  })

  it('guest slot labels', async () => {
    const out = await guestTimes('de', 'en-US')
    expect(out.slot24).toBe('15:30')
    // German writes a 12 hour clock as "3:30 PM"; whether the guest pages lower-case it is not decided by the locale.
    expect(out.slot12).toMatch(/^3:30\s(pm|PM)$/)
  })

  it('the confirmation and the slot list heading', async () => {
    const out = await guestDates('de', 'en-US')
    expect(out.confirmation).toContain('Freitag, 15. Januar 2027, 15:30 to 16:00, Europe/Berlin (')
    expect(out.confirmation12).toMatch(/, 3:30\s(pm|PM) to 4:00\s(pm|PM), /)
    expect(out.slotHeading).toBe('Times on Freitag 15. Januar')
  })

  it('numbers, weekday and name lists, relative times', async () => {
    expect(await numbersAndLists('de', 'en-US')).toEqual({ ...ENGLISH['de-DE'].numbersAndLists, ago: 'gestern', words: 'Google und LDAP' })
  })

  it('report counts and percentages', async () => {
    expect(await reportFigures('de', 'en-US')).toEqual({
      total: '12.345',
      totalChange: 'Up 50\u00a0% vs previous',
      cancelled: '17\u00a0% of bookings',
      noShow: '5,0\u00a0% of meetings',
    })
  })

  it('a time range in 12 hours names the day period once', async () => {
    expect((await hostTimes('de', 'en-US')).range12).toBe('3:30 to 4:00 PM')
  })

  it('the calendar: heading, day names, weekday names and the announced month', async () => {
    expect(await calendar('de', 'en-US')).toEqual(ENGLISH['de-DE'].calendar)
  })
})

describe('other pages and browsers', () => {
  // German writes the day period like English does; Japanese shows that the slot label really follows the page.
  it('a Japanese page writes guest times the Japanese way', async () => {
    const out = await guestTimes('ja', 'en-US')
    expect(out.slot12).toContain('\u5348\u5f8c')
    expect((await guestDates('ja', 'en-US')).confirmation12).toContain('\u5348\u5f8c3:30')
  })

  it('a Korean page keeps both day periods in a time range, as Korean writes them first', async () => {
    expect((await hostTimes('ko', 'en-US')).range12).toBe('\uc624\ud6c4 3:30 to \uc624\ud6c4 4:00')
  })

  it('a German page keeps an Austrian browser\'s own format (J\u00e4nner)', async () => {
    expect((await hostTimes('de', 'de-AT')).dayLong).toBe('Freitag, 15. J\u00e4nner 2027')
    expect((await calendar('de', 'de-AT')).heading).toBe('J\u00e4nner 2027')
    expect((await numbersAndLists('de', 'de-AT')).count).toBe('12\u00a0345')
  })

  it.each(['fa', 'ar-SA'])('a %s page names the months the calendar grid shows (Gregorian), not its own calendar\'s', async (lang) => {
    const gregorian = new Intl.DateTimeFormat(`${lang}-u-ca-gregory-nu-latn`, { month: 'long', year: 'numeric', timeZone: 'UTC' })
    expect((await calendar(lang, 'en-US')).heading).toBe(gregorian.format(new Date('2027-01-15T12:00:00Z')))
    const own = new Intl.DateTimeFormat(`${lang}-u-ca-gregory-nu-latn`, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: ZONE })
    expect((await hostTimes(lang, 'en-US')).dayLong).toBe(own.format(new Date(INSTANT)))
  })

  it('a pt_BR page, as Frappe writes it, reads Brazilian Portuguese', async () => {
    expect((await hostTimes('pt_BR', 'en-US')).dayLong).toBe('sexta-feira, 15 de janeiro de 2027')
  })
})

describe('one screen shows one year and one kind of digits', () => {
  // Thai dates default to Buddhist years (2570), which the calendar grid does not use.
  it('a th page says 2027 in the calendar heading, the day labels and the date filter', async () => {
    const out = await oneScreen('th', 'en-US')
    for (const part of ['heading', 'cellName', 'dayLabel', 'filterButton'] as const) {
      expect.soft(out[part], part).toContain('2027')
      expect.soft(out[part], part).not.toContain('2570')
    }
  })

  it.each(['fa', 'ar'])('a %s page in an ar-EG browser writes heading, cells and slot times in Latin digits', async (lang) => {
    const out = await oneScreen(lang, 'ar-EG')
    expect.soft(out.heading).toContain('2027')
    expect.soft(out.cells).toEqual(Array.from({ length: 31 }, (_, i) => String(i + 1)))
    for (const text of [out.heading, out.cellName, out.dayLabel, out.filterButton, out.slotHeading, ...out.slotTimes]) {
      expect.soft(text).not.toMatch(OTHER_DIGITS)
    }
    expect(out.slotTimes).toHaveLength(2)
    expect.soft(out.slotTimes[0]).toContain('3:30')
    expect.soft(out.slotTimes[1]).toContain('4:00')
  })
})

describe('the bookings chart axis', () => {
  it('groups thousands on a German page', async () => {
    expect(await chartAxis('de', 'en-US')).toEqual(['0', '1.000', '2.000', '3.000', '4.000', '5.000'])
  })

  // develop printed the number itself, whatever the browser
  it.each(['en-US', 'en-GB', 'de-DE'])('stays plain on an English page in a %s browser', async (browser) => {
    expect(await chartAxis('en', browser)).toEqual(['0', '1000', '2000', '3000', '4000', '5000'])
  })
})
