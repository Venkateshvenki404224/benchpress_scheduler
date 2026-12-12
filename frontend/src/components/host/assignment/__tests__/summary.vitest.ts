// A-05: the one-line summaries of 44-ux.md §0.2, with the examples the spec gives (en-US list and weekday formats).
import { describe, expect, it } from 'vitest'
import { conditionText, daysText, eventTypesText, hostsText, methodLabel, ruleSentence, scopeParts, typesText, weekdayName, whoText } from '../summary'

describe('assignment rule summaries', () => {
  it('methodLabel shows sentence case, never the stored value', () => {
    expect(methodLabel('Round Robin')).toBe('Round robin')
    expect(methodLabel('Load Balancing')).toBe('Load balancing')
    expect(methodLabel('')).toBe('Round robin')
  })

  it('conditionText: any answer, is, is A or B, includes for checkboxes', () => {
    expect(conditionText({ question_key: '' })).toBe('Any answer')
    const q = { question_key: 'product', question_label: 'Which product?', question_type: 'dropdown' }
    expect(conditionText({ ...q, answer_values: ['Hardware'] }, 'en-US')).toBe('When "Which product?" is Hardware')
    expect(conditionText({ ...q, answer_values: ['Hardware', 'Billing'] }, 'en-US')).toBe('When "Which product?" is Hardware or Billing')
    expect(
      conditionText({ question_key: 'topics', question_label: 'Topics', question_type: 'checkboxes', answer_values: ['Setup', 'Billing', 'Training'] }, 'en-US'),
    ).toBe('When "Topics" includes Setup, Billing, or Training')
    expect(conditionText({ question_key: 'notes', question_label: 'Notes', question_type: 'short text', answer_values: ['vip'] }, 'en-US')).toBe(
      'When "Notes" is vip',
    )
  })

  it('daysText: every day, runs of three or more, single and paired days, no wrap', () => {
    expect(daysText([], 'en-US')).toBe('Every day')
    expect(daysText(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], 'en-US')).toBe('Every day')
    expect(daysText(['Friday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday'], 'en-US')).toBe('Mon to Fri')
    expect(daysText(['Saturday', 'Sunday'], 'en-US')).toBe('Sat, Sun')
    expect(daysText(['Monday', 'Tuesday', 'Wednesday', 'Friday'], 'en-US')).toBe('Mon to Wed, Fri')
    expect(daysText(['Monday', 'Wednesday'], 'en-US')).toBe('Mon, Wed')
    expect(daysText(['Sunday', 'Monday'], 'en-US')).toBe('Mon, Sun')
  })

  it('weekdayName starts on Monday', () => {
    expect(weekdayName(0, 'long', 'en-US')).toBe('Monday')
    expect(weekdayName(6, 'short', 'en-US')).toBe('Sun')
  })

  it('hostsText and eventTypesText shorten long lists', () => {
    expect(hostsText(['Demo Host Two', 'Demo Host Three'])).toBe('Demo Host Two, Demo Host Three')
    expect(hostsText(['Demo Host One', 'Demo Host Two', 'Demo Host Three', 'Four', 'Five'])).toBe('Demo Host One, Demo Host Two, Demo Host Three and 2 more')
    expect(eventTypesText(['Support call'])).toBe('Support call')
    expect(eventTypesText(['Support call', 'Demo'])).toBe('Support call, Demo')
    expect(eventTypesText(['Support call', 'Demo', 'Intro'])).toBe('Support call and 2 more')
  })
})

describe('Option C: the rule sentence and the list row', () => {
  const base = { types: ['Support call'], answers: [], days: [], method: 'Round Robin', hosts: ['Ravi', 'Meena'] }

  it('one event type, any answer, every day, round robin, two hosts', () => {
    expect(ruleSentence(base, 'en-US')).toBe('Support call bookings go to Ravi, then Meena, taking turns. Other event types are not affected.')
  })

  it('nothing ticked yet', () => {
    expect(ruleSentence({ ...base, types: [] }, 'en-US')).toBe('Choose which bookings this rule is for.')
  })

  it('with an answer', () => {
    const s = ruleSentence({ ...base, types: ['Product demo'], question: { label: 'Which product?', type: 'dropdown' }, answers: ['Hardware'] }, 'en-US')
    expect(s).toBe('When "Which product?" is Hardware, Product demo bookings go to Ravi, then Meena, taking turns. Other event types are not affected.')
  })

  it('with days and load balancing', () => {
    const s = ruleSentence({ ...base, types: ['Product demo', 'Support call'], days: ['Saturday', 'Sunday'], method: 'Load Balancing', hosts: ['Lena', 'Asha'] }, 'en-US')
    expect(s).toBe(
      'Product demo and Support call bookings on Sat, Sun go to Lena or Asha, whoever has fewer upcoming meetings. Other event types are not affected.',
    )
  })

  it('one host, no hosts yet, an off rule, a checkboxes question with days', () => {
    expect(ruleSentence({ ...base, hosts: ['Ravi'] }, 'en-US')).toBe('Support call bookings go to Ravi. Other event types are not affected.')
    expect(ruleSentence({ ...base, hosts: [] }, 'en-US')).toBe('Support call bookings go to the hosts you choose. Other event types are not affected.')
    expect(ruleSentence({ ...base, off: true }, 'en-US')).toMatch(/^This rule is off\. Support call bookings/)
    expect(
      ruleSentence({ ...base, question: { label: 'Topics', type: 'checkboxes' }, answers: ['Setup', 'Billing'], days: ['Monday', 'Tuesday', 'Wednesday'] }, 'en-US'),
    ).toBe('When "Topics" includes Setup or Billing and the meeting is on Mon to Wed, Support call bookings go to Ravi, then Meena, taking turns. Other event types are not affected.')
  })

  it('Select all says "has today", for a team and for the workspace (review 1)', () => {
    const two = { ...base, types: ['Product demo', 'Support call'] }
    expect(ruleSentence({ ...two, everyOf: { team: 'Sales' } }, 'en-US')).toBe(
      'Bookings of every round robin event type Sales has today go to Ravi, then Meena, taking turns. Other event types are not affected.',
    )
    expect(ruleSentence({ ...two, everyOf: { team: '' } }, 'en-US')).toBe(
      'Bookings of every round robin event type the workspace has today go to Ravi, then Meena, taking turns. Other event types are not affected.',
    )
    // A team with one round robin event type: its name reads better than "every".
    expect(ruleSentence({ ...base, everyOf: { team: 'Sales' } }, 'en-US')).toMatch(/^Support call bookings/)
  })

  it('the longest common case stays within three lines of 65 characters (review 7)', () => {
    const s = ruleSentence(
      {
        types: ['Product demo', 'Support call', 'Onboarding call'],
        question: { label: 'Which product?', type: 'dropdown' },
        answers: ['Hardware', 'Billing'],
        days: ['Saturday', 'Sunday'],
        method: 'Round Robin',
        hosts: ['Ravi', 'Meena', 'Asha', 'Lena'],
      },
      'en-US',
    )
    expect(s).toBe(
      'When "Which product?" is Hardware or Billing and the meeting is on Sat, Sun, bookings of Product demo and 2 other event types go to Ravi, Meena, Asha and 1 more, taking turns. Other event types are not affected.',
    )
    // Greedy wrap, as the browser does. The box is 65ch wide: 65 widths of "0", which in IBM Plex Sans at 14 px holds
    // about 78 characters of prose; 72 keeps a margin. The real height is measured in the browser at 1190 x 770 (qa).
    const lines: string[] = []
    for (const word of s.split(' ')) {
      const last = lines[lines.length - 1]
      if (last !== undefined && (last + ' ' + word).length <= 72) lines[lines.length - 1] = last + ' ' + word
      else lines.push(word)
    }
    expect(lines.length).toBeLessThanOrEqual(3)
  })

  it('whoText: turn order for round robin, "or" for load balancing', () => {
    expect(whoText('Round Robin', ['Ravi', 'Meena'])).toBe('Ravi, then Meena')
    expect(whoText('Round Robin', ['Ravi', 'Meena', 'Asha'])).toBe('Ravi, then Meena, then Asha')
    expect(whoText('Load Balancing', ['Lena', 'Asha'], 'en-US')).toBe('Lena or Asha')
    expect(whoText('Load Balancing', ['Lena', 'Asha', 'Ravi', 'Meena', 'Tom'])).toBe('Lena, Asha, Ravi or 2 more')
    expect(whoText('Round Robin', ['A', 'B', 'C', 'D'])).toBe('A, B, C and 1 more')
  })

  it('scopeParts: event types, the answer, the days', () => {
    const r = { event_types: [{ title: 'Product demo' }], question_key: 'product', question_label: 'Which product?', question_type: 'dropdown', answer_values: ['Hardware'], days: [] }
    expect(scopeParts(r, 'en-US')).toEqual({ types: 'Product demo', condition: 'when "Which product?" is Hardware', days: 'every day' })
    const w = { event_types: [{ title: 'Product demo' }, { title: 'Support call' }], question_key: '', days: ['Saturday', 'Sunday'] }
    expect(scopeParts(w, 'en-US')).toEqual({ types: 'Product demo and Support call', condition: '', days: 'on Sat, Sun' })
    expect(typesText(['A', 'B', 'C'])).toBe('A and 2 more')
  })
})
