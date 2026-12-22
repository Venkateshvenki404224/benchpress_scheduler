// What "Book a demo" on the product page books now, or why the button is hidden (landing/demo_link.py).
import { api } from '@/api'

export interface LandingLinkStatus {
  page_on: boolean
  /** "missing": no default event type was made yet. "pending": the default waits for the page to be turned on. */
  state: 'working' | 'none' | 'off' | 'owner_off' | 'no_hours' | 'missing' | 'pending'
  title: string
  owner: string
  path: string
  /** Who turning the page on makes bookable, while it is off. */
  next_owner: { display_name: string; has_hours: boolean; will_enrol: boolean } | null
}

export const getLandingLinkStatus = () => api.get<LandingLinkStatus>('admin.get_landing_link_status')
