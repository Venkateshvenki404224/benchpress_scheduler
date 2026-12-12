// @vitest-environment jsdom
// SEC-03: a team manager edits the team's name and description; only an admin changes the members.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
const admin = { value: false }
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) } }))
vi.mock('@/stores/session', () => ({ isAdmin: () => admin.value }))
vi.mock('vue-router', async (orig) => ({ ...((await orig()) as object), useRoute: () => ({ params: { name: 'TEAM-1' }, query: {} }) }))
import TeamDetail from './TeamDetail.vue'

const team = {
  name: 'TEAM-1',
  title: 'Demo Sales',
  slug: 'demo-sales',
  description: '',
  can_manage: true,
  members: [
    { host: 'H1', display_name: 'Demo Host One', is_manager: 1 },
    { host: 'H2', display_name: 'Demo Host Two', is_manager: 0 },
  ],
}

function routeGet(url: string) {
  if (url === 'host.get_team') return Promise.resolve(team)
  if (url === 'host.list_hosts_for_picker') return Promise.resolve([{ name: 'H9', display_name: 'Demo Admin' }])
  if (url.startsWith('host.get_team_counts')) return Promise.resolve({ rule_text: '', rows: [] })
  return Promise.resolve({ rule_text: '', rows: [] })
}

async function openEditor() {
  const w = mount(TeamDetail, { attachTo: document.body, global: { stubs: { RouterLink: true, TeamCounts: true } } })
  await flushPromises()
  await w.get('[data-testid=team-edit]').trigger('click')
  await flushPromises()
  return w
}

const q = (sel: string) => document.body.querySelector(sel) as HTMLElement | null

describe('Team detail editor', () => {
  beforeEach(() => {
    get.mockReset().mockImplementation(routeGet)
    post.mockReset().mockImplementation((_u: string, body: any) => Promise.resolve({ ...team, title: body.team.title }))
  })
  afterEach(() => {
    document.body.replaceChildren()
  })

  it('a team manager sees the members read-only, a plain note, and saves without members', async () => {
    admin.value = false
    const w = await openEditor()
    expect(q('[data-testid=team-members-readonly]')).not.toBeNull()
    expect(q('[data-testid=team-members-note]')?.textContent).toBe('Only a Scheduler admin can add or remove members or change who is a manager.')
    expect(document.body.textContent).not.toContain('Add a member')
    expect(document.body.querySelectorAll('[data-testid=team-edit-dialog] button').length).toBeGreaterThan(0)
    expect([...document.body.querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Remove')).toBe(false)
    expect(get).not.toHaveBeenCalledWith('host.list_hosts_for_picker', expect.anything())
    ;(q('[data-testid=team-save]') as HTMLButtonElement).click()
    await flushPromises()
    expect(post).toHaveBeenCalledTimes(1)
    const body = post.mock.calls[0][1]
    expect(body.team).toEqual({ name: 'TEAM-1', title: 'Demo Sales', description: '' })
    expect('members' in body.team).toBe(false)
    w.unmount()
  })

  it('an admin can still change the members', async () => {
    admin.value = true
    const w = await openEditor()
    expect(q('[data-testid=team-members-readonly]')).toBeNull()
    expect([...document.body.querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Remove')).toBe(true)
    expect(get).toHaveBeenCalledWith('host.list_hosts_for_picker', {})
    ;(q('[data-testid=team-save]') as HTMLButtonElement).click()
    await flushPromises()
    expect(post.mock.calls[0][1].team.members).toEqual([
      { host: 'H1', is_manager: 1 },
      { host: 'H2', is_manager: 0 },
    ])
    w.unmount()
  })

  it('removing a member asks first (UiAlertDialog, focus on Keep member) and only an admin sees Remove', async () => {
    admin.value = false
    let w = mount(TeamDetail, { attachTo: document.body, global: { stubs: { RouterLink: true, TeamCounts: true } } })
    await flushPromises()
    expect(q('[data-testid^="member-remove-"]')).toBeNull()
    w.unmount()
    document.body.replaceChildren()

    admin.value = true
    post.mockReset().mockImplementation((_u: string, body: any) => Promise.resolve({ ...team, members: team.members.filter((m) => body.team.members.some((x: any) => x.host === m.host)) }))
    w = mount(TeamDetail, { attachTo: document.body, global: { stubs: { RouterLink: true, TeamCounts: true } } })
    await flushPromises()
    ;(q('[data-testid=member-remove-H2]') as HTMLButtonElement).click()
    await flushPromises()
    const dlg = q('[data-testid=member-remove-dialog]')
    expect(dlg?.getAttribute('role')).toBe('alertdialog')
    expect(dlg?.textContent).toContain('Remove Demo Host Two from Demo Sales?')
    expect(post).not.toHaveBeenCalled()
    expect(document.activeElement?.getAttribute('data-testid')).toBe('member-remove-keep')
    ;(q('[data-testid=member-remove-confirm]') as HTMLButtonElement).click()
    await flushPromises()
    expect(post).toHaveBeenCalledWith('host.save_team', { team: { name: 'TEAM-1', members: [{ host: 'H1', is_manager: 1 }] } })
    expect(q('[data-testid=member-H2]')).toBeNull()
    w.unmount()
  })
})
