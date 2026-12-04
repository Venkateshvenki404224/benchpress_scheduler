// Time zone helpers for host screens: the browser's zone and a searchable option list.
import type { UiComboOption } from '@/components/ui'

const ALIASES: Record<string, string> = {
  'Asia/Calcutta': 'Kolkata, India',
  'Asia/Saigon': 'Ho Chi Minh City',
  'Asia/Rangoon': 'Yangon',
  'Asia/Katmandu': 'Kathmandu',
  'Europe/Kiev': 'Kyiv',
}

export function browserZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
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
    cache = names.map((n) => ({ value: n, label: n.replace(/_/g, ' '), hint: [abbr(n), ALIASES[n]].filter(Boolean).join(' · ') }))
  }
  if (extra && !cache.some((o) => o.value === extra)) return [{ value: extra, label: extra.replace(/_/g, ' ') }, ...cache]
  return cache
}
