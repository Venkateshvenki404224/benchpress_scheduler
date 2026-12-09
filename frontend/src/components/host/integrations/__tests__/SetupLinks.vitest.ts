// @vitest-environment jsdom
// Setup links on the Google and Zoho key forms: the provider consoles and the setup guide, in a new tab.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import SetupLinks from '../SetupLinks.vue'

const mocks = { __: (s: string) => s }
const show = (props: { provider: string; dc?: string }) => mount(SetupLinks, { props, global: { mocks } })
const href = (w: ReturnType<typeof show>, key: string) => w.get(`[data-testid=setup-link-${key}]`).attributes('href')

describe('SetupLinks', () => {
  it('Google: APIs, consent screen, credentials and the guide, each in a new tab', () => {
    const w = show({ provider: 'google' })
    expect(href(w, 'google-apis')).toBe('https://console.cloud.google.com/apis/library')
    expect(href(w, 'google-consent')).toBe('https://console.cloud.google.com/apis/credentials/consent')
    expect(href(w, 'google-credentials')).toBe('https://console.cloud.google.com/apis/credentials')
    expect(href(w, 'guide')).toMatch(/docs\/INTEGRATIONS\.md#2-google-client$/)
    for (const a of w.findAll('a')) {
      expect(a.attributes('target')).toBe('_blank')
      expect(a.attributes('rel')).toContain('noopener')
    }
  })

  it('Zoho: the API console follows the data centre', () => {
    expect(href(show({ provider: 'zoho' }), 'zoho-console')).toBe('https://api-console.zoho.com')
    expect(href(show({ provider: 'zoho', dc: 'in' }), 'zoho-console')).toBe('https://api-console.zoho.in')
    expect(href(show({ provider: 'zoho', dc: 'eu' }), 'zoho-console')).toBe('https://api-console.zoho.eu')
    expect(href(show({ provider: 'zoho', dc: 'eu' }), 'guide')).toMatch(/#3-zoho-client$/)
  })
})
