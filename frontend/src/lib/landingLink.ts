// What "Book a demo" on the product page books now, or why the button is hidden (landing/demo_link.py).
import { api } from '@/api'

export interface LandingLinkStatus {
  page_on: boolean
  /** "missing": no default event type was made yet. "pending": the default waits, for the page to be turned on or, while
   * the page is on, for an admin to turn the event type on. */
  state: 'working' | 'none' | 'off' | 'owner_off' | 'no_hours' | 'missing' | 'pending'
  title: string
  owner: string
  path: string
  /** Who that makes bookable. `gets_hours`: they have no schedule yet, so turning the page on adds weekly hours. */
  next_owner: { display_name: string; has_hours: boolean; gets_hours: boolean } | null
}

export const getLandingLinkStatus = () => api.get<LandingLinkStatus>('admin.get_landing_link_status')
