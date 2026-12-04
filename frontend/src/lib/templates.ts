// Starting points for "New event type" (R-EVT-14). A template only fills the form: nothing is saved until the host
// presses Create. Built lazily so the words go through __().
import { __ } from '@/i18n'
import { blankForm, type EventTypeForm, type QuestionRow, type ReminderRow } from '@/components/host/eventtype/model'

export interface EventTemplate {
  id: string
  label: string
  /** True when the template's kind needs a team owner (round robin, collective). */
  needsTeam: boolean
  form: EventTypeForm
}

const q = (key: string, label: string, type: QuestionRow['type'], required = false, options = ''): QuestionRow => ({ key, label, type, required, options, isNew: true })
const hourBefore: ReminderRow = { minutes_before: 60, recipient: 'Invitee' }
const dayBefore: ReminderRow = { minutes_before: 1440, recipient: 'Invitee' }

function make(id: string, label: string, patch: Partial<EventTypeForm>): EventTemplate {
  const form: EventTypeForm = { ...blankForm(), ...patch }
  return { id, label, needsTeam: form.kind === 'Round robin' || form.kind === 'Collective', form }
}

export function eventTemplates(): EventTemplate[] {
  return [
    make('intro-call', __('Intro call (15 min)'), {
      title: __('Intro call'),
      slug: 'intro-call',
      description: __('A quick call to say hello and see how we can help.'),
      duration_minutes: 15,
      color: '#4361EE',
      min_notice_minutes: 120,
      reminders: [{ ...hourBefore }],
    }),
    make('sales-demo', __('Sales demo (30 min)'), {
      title: __('Sales demo'),
      slug: 'sales-demo',
      description: __('A 30 minute walk through the product, with time for your questions.'),
      duration_minutes: 30,
      color: '#E2751A',
      buffer_after_min: 10,
      min_notice_minutes: 240,
      window_days: 60,
      questions: [q('company_name', __('Company name'), 'short text', true), q('what_to_see', __('What would you like to see?'), 'long text')],
      reminders: [{ ...dayBefore }, { ...hourBefore }],
    }),
    make('interview', __('Team interview (collective)'), {
      title: __('Team interview'),
      slug: 'team-interview',
      description: __('Meet the whole panel in one conversation.'),
      kind: 'Collective',
      owner_kind: 'Team',
      duration_minutes: 45,
      color: '#805DCA',
      buffer_before_min: 5,
      buffer_after_min: 10,
      min_notice_minutes: 1440,
      requires_confirmation: true,
      questions: [q('role_applied', __('Role you are applying for'), 'short text', true), q('profile_link', __('Link to your profile or CV'), 'short text')],
      reminders: [{ ...dayBefore }],
    }),
    make('support-call', __('Support call (round robin)'), {
      title: __('Support call'),
      slug: 'support-call',
      description: __('Talk to the next available person on the team.'),
      kind: 'Round robin',
      owner_kind: 'Team',
      duration_minutes: 30,
      color: '#0F8C80',
      buffer_after_min: 5,
      min_notice_minutes: 60,
      questions: [q('topic', __('What do you need help with?'), 'long text', true)],
      reminders: [{ ...hourBefore }],
    }),
    make('webinar', __('Webinar (group)'), {
      title: __('Product webinar'),
      slug: 'product-webinar',
      description: __('A live session. Several people share the same time.'),
      kind: 'Group',
      duration_minutes: 60,
      color: '#C2347F',
      seats: 20,
      show_seats_left: true,
      window_days: 45,
      reminders: [{ ...dayBefore }, { ...hourBefore }],
    }),
  ]
}

export function findTemplate(id: string | null | undefined): EventTemplate | null {
  return eventTemplates().find((t) => t.id === id) || null
}
