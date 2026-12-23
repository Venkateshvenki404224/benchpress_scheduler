// One-line summaries of an assignment rule for the Settings list (docs/assignment-rules/44-ux.md §0.2). The server
// sends the parts (question label and type, answer values, weekday names, host and event type names); the words are
// built here so they follow the reader's language (Intl list and weekday formats) and go through __().
import { __, pageLocale } from '@/i18n'

/** Stored method values (Scheduler Assignment Rule.rule, Scheduler Event Type.assignment_method). */
export type AssignMethod = 'Round Robin' | 'Load Balancing'

/** Weekday names as the server stores them, Monday first. */
export const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'] as const

/** "Round robin" / "Load balancing": the stored value is never shown as is (44-ux §0.1). */
export function methodLabel(value: string | null | undefined): string {
  return value === 'Load Balancing' ? __('Load balancing') : __('Round robin')
}

/** A weekday name from Intl: 0 = Monday. 1 Jan 2024 was a Monday (UTC). */
export function weekdayName(index: number, width: 'short' | 'long' = 'short', locale = pageLocale()): string {
  return new Intl.DateTimeFormat(locale, { weekday: width, timeZone: 'UTC' }).format(new Date(Date.UTC(2024, 0, 1 + index)))
}

function orList(values: string[], locale = pageLocale()): string {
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

function andList(values: string[], locale = pageLocale()): string {
  try {
    return new Intl.ListFormat(locale, { type: 'conjunction' }).format(values)
  } catch {
    return values.join(', ')
  }
}

/** Event type titles for a sentence or a list row: 'Support call', 'Product demo and Support call', 'Product demo and 2 more'. */
export function typesText(titles: string[], locale?: string): string {
  const list = titles.filter(Boolean)
  if (list.length <= 2) return andList(list, locale)
  return __('{0} and {1} more', [list[0], list.length - 1])
}

/**
 * Who gets the meeting, as people (Option C list and sentence): round robin in turn order, 'Ravi, then Meena';
 * load balancing, 'Lena or Asha'. Up to three names; more: 'Ravi, Meena, Asha and 2 more' / 'Lena, Asha, Ravi or 2 more'.
 */
export function whoText(method: string | null | undefined, names: string[], locale?: string): string {
  const list = names.filter(Boolean)
  const lb = method === 'Load Balancing'
  if (list.length > 3) return lb ? __('{0} or {1} more', [list.slice(0, 3).join(', '), list.length - 3]) : hostsText(list)
  if (lb) return orList(list, locale)
  return list.reduce((acc, n, i) => (i === 0 ? n : __('{0}, then {1}', [acc, n])), '')
}

/** The answers in a sentence: 'Hardware', 'Hardware or Billing'; more than three: 'Hardware, Software, Billing or 2 more'. */
function answersText(values: string[], locale?: string): string {
  const list = values.filter(Boolean)
  if (list.length <= 3) return orList(list, locale)
  return __('{0} or {1} more', [list.slice(0, 3).join(', '), list.length - 3])
}

export interface ScopeParts {
  /** 'Product demo and Support call' */
  types: string
  /** 'when "Which product?" is Hardware', or '' for any answer. */
  condition: string
  /** 'every day' or 'on Sat, Sun'. */
  days: string
}

/** What a rule covers, for its list row: `Product demo, when "Which product?" is Hardware, every day`. */
export function scopeParts(
  rule: ConditionParts & { event_types?: { title: string }[] | null; days?: string[] | null },
  locale?: string,
): ScopeParts {
  const types = typesText((rule.event_types || []).map((e) => e.title), locale)
  let condition = ''
  if (rule.question_key) {
    const label = rule.question_label || rule.question_key
    const values = answersText(rule.answer_values || [], locale)
    condition = rule.question_type === 'checkboxes' ? __('when "{0}" includes {1}', [label, values]) : __('when "{0}" is {1}', [label, values])
  }
  const d = (rule.days || []).filter((x) => WEEKDAYS.includes(x as (typeof WEEKDAYS)[number]))
  const days = d.length && new Set(d).size < 7 ? __('on {0}', [daysText(d, locale)]) : __('every day')
  return { types, condition, days }
}

export interface SentenceParts {
  /** The titles of the ticked event types, in the form's order. */
  types: string[]
  /** Set when the ticked types are every round robin event type of the chosen team today ('' = the workspace). */
  everyOf?: { team: string } | null
  question?: { label: string; type: string } | null
  answers: string[]
  days: string[]
  method: string
  hosts: string[]
  /** The rule being edited is off. */
  off?: boolean
}

/**
 * The rule in one plain sentence (Option C editor, design.md §2): rebuilt on every change, it ends by saying what is
 * left alone. Whole-sentence templates (no glued fragments), the lists shortened by the helpers above so it stays at
 * three lines or fewer at 65 characters a line.
 */
export function ruleSentence(p: SentenceParts, locale?: string): string {
  const types = p.types.filter(Boolean)
  if (!types.length) return __('Choose which bookings this rule is for.')
  // Two forms of the subject: one that opens the sentence, one that follows a leading "When ..., " (DR2-02).
  let subject: string
  let subjectMid: string
  if (p.everyOf && types.length >= 2) {
    subject = p.everyOf.team
      ? __('Bookings of every round robin event type {0} has today', [p.everyOf.team])
      : __('Bookings of every round robin event type the workspace has today')
    subjectMid = p.everyOf.team
      ? __('bookings of every round robin event type {0} has today', [p.everyOf.team])
      : __('bookings of every round robin event type the workspace has today')
  } else if (types.length === 1) subject = subjectMid = __('{0} bookings', [types[0]])
  else if (types.length === 2) subject = subjectMid = __('{0} and {1} bookings', [types[0], types[1]])
  else {
    subject = __('Bookings of {0} and {1} other event types', [types[0], types.length - 1])
    subjectMid = __('bookings of {0} and {1} other event types', [types[0], types.length - 1])
  }

  const names = p.hosts.filter(Boolean)
  const lb = p.method === 'Load Balancing'
  let who: string
  if (!names.length) who = __('the hosts you choose')
  else if (names.length === 1) who = names[0]
  else if (!lb) who = __('{0}, taking turns', [whoText(p.method, names, locale)])
  else if (names.length === 2) who = __('{0}, whoever has fewer upcoming meetings', [whoText(p.method, names, locale)])
  else who = __('{0}, whoever has the fewest upcoming meetings', [whoText(p.method, names, locale)])

  const d = p.days.filter((x) => WEEKDAYS.includes(x as (typeof WEEKDAYS)[number]))
  const days = d.length && new Set(d).size < 7 ? daysText(d, locale) : ''
  const q = p.question
  const answers = p.answers.filter(Boolean).length ? answersText(p.answers, locale) : __('an answer you choose')
  const includes = q?.type === 'checkboxes'
  // The condition leads, so the sentence never reads as a garden path ('... is Hardware go to ...'; DR2-02).
  let main: string
  if (q && days) {
    main = includes
      ? __('When "{0}" includes {1} and the meeting is on {2}, {3} go to {4}.', [q.label, answers, days, subjectMid, who])
      : __('When "{0}" is {1} and the meeting is on {2}, {3} go to {4}.', [q.label, answers, days, subjectMid, who])
  } else if (q) {
    main = includes
      ? __('When "{0}" includes {1}, {2} go to {3}.', [q.label, answers, subjectMid, who])
      : __('When "{0}" is {1}, {2} go to {3}.', [q.label, answers, subjectMid, who])
  } else if (days) main = __('{0} on {1} go to {2}.', [subject, days, who])
  else main = __('{0} go to {1}.', [subject, who])

  const text = main + ' ' + __('Other event types are not affected.')
  return p.off ? __('This rule is off.') + ' ' + text : text
}
