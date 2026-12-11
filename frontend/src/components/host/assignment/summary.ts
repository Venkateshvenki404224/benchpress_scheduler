// One-line summaries of an assignment rule for the Settings list (docs/assignment-rules/44-ux.md §0.2). The server
// sends the parts (question label and type, answer values, weekday names, host and event type names); the words are
// built here so they follow the reader's language (Intl list and weekday formats) and go through __().
import { __ } from '@/i18n'

/** Stored method values (Scheduler Assignment Rule.rule, Scheduler Event Type.assignment_method). */
export type AssignMethod = 'Round Robin' | 'Load Balancing'

/** Weekday names as the server stores them, Monday first. */
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'] as const

/** "Round robin" / "Load balancing": the stored value is never shown as is (44-ux §0.1). */
export function methodLabel(value: string | null | undefined): string {
  return value === 'Load Balancing' ? __('Load balancing') : __('Round robin')
}

/** A weekday name from Intl: 0 = Monday. 1 Jan 2024 was a Monday (UTC). */
export function weekdayName(index: number, width: 'short' | 'long' = 'short', locale?: string): string {
  return new Intl.DateTimeFormat(locale, { weekday: width, timeZone: 'UTC' }).format(new Date(Date.UTC(2024, 0, 1 + index)))
}

function orList(values: string[], locale?: string): string {
  try {
    return new Intl.ListFormat(locale, { type: 'disjunction' }).format(values)
  } catch {
    return values.join(', ')
  }
}

export interface ConditionParts {
  question_key?: string | null
  question_label?: string | null
  question_type?: string | null
  answer_values?: string[] | null
}

/** 'Any answer', 'When "Which product?" is Hardware or Billing', 'When "Topics" includes Setup or Billing'. */
export function conditionText(rule: ConditionParts, locale?: string): string {
  if (!rule.question_key) return __('Any answer')
  const label = rule.question_label || rule.question_key
  const values = (rule.answer_values || []).filter(Boolean)
  const list = orList(values, locale)
  return rule.question_type === 'checkboxes' ? __('When "{0}" includes {1}', [label, list]) : __('When "{0}" is {1}', [label, list])
}

/** 'Every day', 'Mon to Fri', 'Sat, Sun', 'Mon to Wed, Fri'. Runs never wrap from Sunday to Monday. */
export function daysText(days: string[] | null | undefined, locale?: string): string {
  const idx = [...new Set((days || []).map((d) => WEEKDAYS.indexOf(d as (typeof WEEKDAYS)[number])).filter((i) => i >= 0))].sort((a, b) => a - b)
  if (!idx.length || idx.length === 7) return __('Every day')
  const runs: number[][] = []
  for (const i of idx) {
    const last = runs[runs.length - 1]
    if (last && last[last.length - 1] === i - 1) last.push(i)
    else runs.push([i])
  }
  const parts: string[] = []
  for (const run of runs) {
    if (run.length >= 3) parts.push(__('{0} to {1}', [weekdayName(run[0], 'short', locale), weekdayName(run[run.length - 1], 'short', locale)]))
    else for (const i of run) parts.push(weekdayName(i, 'short', locale))
  }
  return parts.join(', ')
}

/** Up to three names, then 'and {0} more'. */
export function hostsText(names: string[]): string {
  const list = names.filter(Boolean)
  if (list.length <= 3) return list.join(', ')
  return __('{0} and {1} more', [list.slice(0, 3).join(', '), list.length - 3])
}

/** Up to two titles, then the first and 'and {0} more'. */
export function eventTypesText(titles: string[]): string {
  const list = titles.filter(Boolean)
  if (list.length <= 2) return list.join(', ')
  return __('{0} and {1} more', [list[0], list.length - 1])
}
