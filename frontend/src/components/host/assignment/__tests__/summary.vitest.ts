// A-05: the one-line summaries of 44-ux.md §0.2, with the examples the spec gives (en-US list and weekday formats).
import { describe, expect, it } from 'vitest'
import { conditionText, daysText, eventTypesText, hostsText, methodLabel, weekdayName } from '../summary'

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
