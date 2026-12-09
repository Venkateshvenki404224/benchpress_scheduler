// @vitest-environment jsdom
// First-run checklist: the four steps, and the note for an admin who has no host profile (no steps at all).
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/stores/session', () => ({ session: { user: 'Administrator', fullName: 'Administrator' } }))

import OnboardingChecklist from '../OnboardingChecklist.vue'

const show = (props: Record<string, unknown>) =>
  mount(OnboardingChecklist, { props: { items: [], ...props }, global: { mocks: { __: (s: string, a?: string[]) => (a || []).reduce((t, v, i) => t.replace(`{${i}}`, v), s) } } })

describe('Onboarding checklist', () => {
  beforeEach(() => {
    localStorage.clear()
    push.mockReset()
  })

  it('shows the four steps to a host', () => {
    const w = show({ items: [{ key: 'profile', done: true }, { key: 'availability', done: false }, { key: 'event_type', done: false }, { key: 'share', done: false }] })
    expect(w.get('[data-testid=checklist]').text()).toContain('Get ready in four steps')
    expect(w.text()).toContain('1 / 4')
    expect(w.find('[data-testid=checklist-no-host]').exists()).toBe(false)
  })

  it('tells an admin without a host profile why there are no steps, and opens People', async () => {
    const w = show({ noHost: true, admin: true })
    const note = w.get('[data-testid=checklist-no-host]')
    expect(note.text()).toContain('Administrator has no host profile')
    await w.get('[data-testid=checklist-no-host-open]').trigger('click')
    expect(push).toHaveBeenCalledWith('/people')
  })

  it('the no-host note can be dismissed and stays dismissed', async () => {
    const w = show({ noHost: true, admin: true })
    await w.get('[data-testid=checklist-no-host-dismiss]').trigger('click')
    expect(w.find('[data-testid=checklist-no-host]').exists()).toBe(false)
    expect(show({ noHost: true, admin: true }).find('[data-testid=checklist-no-host]').exists()).toBe(false)
  })

  it('shows nothing to a non-admin without steps', () => {
    expect(show({ noHost: true }).html()).not.toContain('checklist-no-host')
  })
})
