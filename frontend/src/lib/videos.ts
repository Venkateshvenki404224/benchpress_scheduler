// The how-to videos (video/ in the workspace makes them with Remotion; they ship as public files of the app).
// Each has its captions track and a poster next to it under /assets/benchpress_scheduler/videos/.
import { __ } from '@/i18n'

export type VideoId =
  | 'how-it-works'
  | 'dashboard'
  | 'create-event-type'
  | 'round-robin'
  | 'share-and-embed'
  | 'bookings'
  | 'availability'
  | 'create-team'
  | 'teams'
  | 'reports'
  | 'settings'

export const VIDEOS: Record<VideoId, { title: string; description: string }> = {
  'how-it-works': { title: __('How it all works'), description: __('From inviting your team to a customer booking a time.') },
  dashboard: { title: __('Your dashboard'), description: __('What each part of the dashboard tells you.') },
  'create-event-type': { title: __('Event types, step by step'), description: __('Every part of an event type: who it is for, the kinds, hours, location and questions.') },
  'round-robin': { title: __('Set up round robin'), description: __('Share one link; each booking goes to the next free host.') },
  'share-and-embed': { title: __('Share and embed'), description: __('The booking link, and the inline, pop-up and floating embeds for your website.') },
  bookings: { title: __('Bookings'), description: __('The tabs, filters and everything in a booking.') },
  availability: { title: __('Availability'), description: __('Weekly hours, time zone, date overrides and several schedules.') },
  'create-team': { title: __('Create a team'), description: __('Invite your hosts, make a team and choose its manager.') },
  teams: { title: __('Teams'), description: __('What a team is and how its bookings are shared.') },
  reports: { title: __('Reports'), description: __('The figures, charts and export.') },
  settings: { title: __('Settings and the app'), description: __('Your profile, the workspace settings, and installing the app.') },
}

const BASE = '/assets/benchpress_scheduler/videos/'
export const videoSrc = (id: VideoId) => ({ mp4: `${BASE}${id}.mp4`, vtt: `${BASE}${id}.vtt`, poster: `${BASE}${id}.jpg` })
