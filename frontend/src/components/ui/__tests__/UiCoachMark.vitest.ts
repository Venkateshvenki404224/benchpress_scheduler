// @vitest-environment jsdom
// UiCoachMark (product tours, owner 11 Dec 2026): a non-modal dialog anchored to any element, named by its title and
// described by its text, "2 of 11", focus on Next, Back only after step 1, End tour and Escape end it, a click
// outside does not close it.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { h } from 'vue'
import { UiCoachMark } from '..'
import { press, q, tick, until } from './wave0a/helpers'

let w: VueWrapper | undefined
afterEach(() => {
  w?.unmount()
  w = undefined
  document.body.innerHTML = ''
})

function mountMark(props: Record<string, unknown> = {}) {
  const target = document.createElement('button')
  target.textContent = 'Event types'
  document.body.appendChild(target)
  w = mount(UiCoachMark, {
    attachTo: document.body,
    props: { open: true, reference: target, title: 'Event types', step: 2, total: 11, ...props },
    slots: { default: () => h('p', 'An event type is a meeting people can book.') },
  })
  return { w, target }
}

describe('UiCoachMark', () => {
  it('is a dialog named by its title and described by its text, with the step count', async () => {
    mountMark({ hint: 'Do it now, or choose Next.' })
    const mark = await until(() => q('[data-testid="coachmark"]'))
    expect(mark.getAttribute('role')).toBe('dialog')
    expect(mark.getAttribute('aria-label')).toBe('Event types')
    expect(document.getElementById(mark.getAttribute('aria-describedby')!)!.textContent).toContain('An event type is a meeting')
    expect(q('[data-testid="coachmark-count"]')!.textContent).toBe('2 of 11')
    expect(q('[data-testid="coachmark-hint"]')!.textContent).toBe('Do it now, or choose Next.')
  })

  it('moves focus to Next and emits next, back and end', async () => {
    const { w } = mountMark()
    await until(() => document.activeElement === q('[data-testid="coachmark-next"]'))
    q<HTMLButtonElement>('[data-testid="coachmark-next"]')!.click()
    q<HTMLButtonElement>('[data-testid="coachmark-back"]')!.click()
    q<HTMLButtonElement>('[data-testid="coachmark-end"]')!.click()
    expect(Object.keys(w.emitted())).toEqual(expect.arrayContaining(['next', 'back', 'end']))
  })

  it('has no Back on the first step', async () => {
    mountMark({ step: 1 })
    await until(() => q('[data-testid="coachmark"]'))
    expect(q('[data-testid="coachmark-back"]')).toBeNull()
  })

  it('Escape ends the tour; a click outside does not', async () => {
    const { w, target } = mountMark()
    await until(() => document.activeElement === q('[data-testid="coachmark-next"]'))
    target.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
    target.click()
    await tick()
    expect(w.emitted('end')).toBeUndefined()
    press('Escape', document.activeElement!)
    await until(() => w.emitted('end'))
  })

  it('lines up with the element by align (center when unset)', async () => {
    mountMark()
    expect((await until(() => q('[data-testid="coachmark"]'))).getAttribute('data-align')).toBe('center')
    w?.unmount()
    document.body.innerHTML = ''
    mountMark({ align: 'start' })
    expect((await until(() => q('[data-testid="coachmark"]'))).getAttribute('data-align')).toBe('start')
  })
})
