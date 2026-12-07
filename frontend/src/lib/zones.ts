// Time zone helpers: the current IANA name for old aliases, the browser's zone and a searchable option list.
import type { UiComboOption } from '@/components/ui'

// Old IANA names that browsers still report (Chrome says Asia/Calcutta) and the current name. Every screen shows
// and saves the current one. Same list as LEGACY_ZONES in benchpress_scheduler/engine/tz.py (the server maps too).
export const LEGACY_ZONES: Record<string, string> = {
  'Asia/Calcutta': 'Asia/Kolkata',
  'Asia/Saigon': 'Asia/Ho_Chi_Minh',
  'Asia/Rangoon': 'Asia/Yangon',
  'Asia/Katmandu': 'Asia/Kathmandu',
  'Asia/Dacca': 'Asia/Dhaka',
  'Asia/Thimbu': 'Asia/Thimphu',
  'Asia/Ulan_Bator': 'Asia/Ulaanbaatar',
  'Asia/Macao': 'Asia/Macau',
  'Europe/Kiev': 'Europe/Kyiv',
  'Atlantic/Faeroe': 'Atlantic/Faroe',
  'Africa/Asmera': 'Africa/Asmara',
  'America/Buenos_Aires': 'America/Argentina/Buenos_Aires',
  'America/Godthab': 'America/Nuuk',
  'Pacific/Ponape': 'Pacific/Pohnpei',
  'Pacific/Truk': 'Pacific/Chuuk',
}
/** Country or city words for old aliases, so a search for "India" or "Kolkata" finds the zone. */
export const ZONE_WORDS: Record<string, string> = {
  'Asia/Kolkata': 'India Calcutta',
  'Asia/Ho_Chi_Minh': 'Vietnam Saigon',
  'Asia/Yangon': 'Myanmar Rangoon',
  'Asia/Kathmandu': 'Nepal',
  'Europe/Kyiv': 'Ukraine Kiev',
  'America/Argentina/Buenos_Aires': 'Argentina',
  'Pacific/Pohnpei': 'Micronesia',
}

const accepted = new Map<string, boolean>()
function works(zone: string): boolean {
  if (!accepted.has(zone)) {
    try {
      new Intl.DateTimeFormat('en', { timeZone: zone })
      accepted.set(zone, true)
    } catch {
      accepted.set(zone, false)
    }
  }
  return accepted.get(zone)!
}

/** 'Asia/Calcutta' -> 'Asia/Kolkata'. Any other name is returned as it is (also when the browser lacks the new name). */
export function canonicalZone(zone: string): string {
  const n = LEGACY_ZONES[zone]
  return n && works(n) ? n : zone
}

export function browserZone(): string {
  try {
    return canonicalZone(Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC')
  } catch {
    return 'UTC'
  }
}

function abbr(zone: string): string {
  try {
    return new Intl.DateTimeFormat('en', { timeZone: zone, timeZoneName: 'short' }).formatToParts(new Date()).find((p) => p.type === 'timeZoneName')?.value || ''
  } catch {
    return ''
  }
}

let cache: UiComboOption[] | null = null
export function zoneOptions(extra?: string): UiComboOption[] {
  if (!cache) {
    let names: string[] = []
    try {
      names = (Intl as any).supportedValuesOf('timeZone') as string[]
    } catch {
      names = []
    }
    if (!names.length) names = ['Europe/London', 'Europe/Paris', 'America/New_York', 'America/Los_Angeles', 'Asia/Kolkata', 'Asia/Dubai', 'Asia/Singapore', 'Australia/Sydney']
    if (!names.includes('UTC')) names = ['UTC', ...names]
    names = [...new Set(names.map(canonicalZone))].sort((a, b) => (a === 'UTC' ? -1 : b === 'UTC' ? 1 : a.localeCompare(b)))
    cache = names.map((n) => ({ value: n, label: n.replace(/_/g, ' '), hint: abbr(n), keywords: ZONE_WORDS[n] }))
  }
  // A saved value that is not in the list (an old alias saved before the server mapped names) keeps its value and
  // shows the current name.
  if (extra && !cache.some((o) => o.value === extra)) return [{ value: extra, label: canonicalZone(extra).replace(/_/g, ' '), hint: abbr(extra) }, ...cache]
  return cache
}
