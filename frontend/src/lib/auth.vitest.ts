// @vitest-environment jsdom
// The sign-in journey's helpers (lib/auth.ts): Frappe's answers in our words, and where a sign-in goes.
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  afterPasswordTarget,
  checkEmail,
  frappeCall,
  loginErrorText,
  otpPrompt,
  passwordOutcome,
  sameSitePath,
  signInTarget,
  signUpOutcome,
  strengthWord,
} from './auth'

const O = 'http://scheduler.localhost:8020'
const msgs = (text: string) => ({ _server_messages: JSON.stringify([JSON.stringify({ message: text })]) })

describe('sameSitePath', () => {
  it('keeps paths on this site and drops everything else', () => {
    expect(sameSitePath('/scheduler/bookings?x=1#a', O)).toBe('/scheduler/bookings?x=1#a')
    expect(sameSitePath(O + '/scheduler', O)).toBe('/scheduler')
    expect(sameSitePath('welcome', O)).toBe('/welcome')
    // the URL standard reads "http:x" on an http page as a path on this site, which is where a browser goes too
    expect(sameSitePath('http:evil.example.com', O)).toBe('/evil.example.com')
    for (const bad of ['', '//evil.example.com', 'https://evil.example.com/x', '/\\evil', 'javascript:alert(1)', 'ftp://x/y', null])
      expect(sameSitePath(bad, O), String(bad)).toBe('')
  })
})

describe('where a sign-in goes', () => {
  it('redirect_to, then redirect-to, then the home page, then /scheduler', () => {
    expect(signInTarget({ redirect_to: O + '/book/x', home_page: '/scheduler' }, '/scheduler/people', O)).toBe('/book/x')
    expect(signInTarget({ home_page: '/scheduler' }, '/scheduler/people', O)).toBe('/scheduler/people')
    expect(signInTarget({ home_page: '/scheduler' }, '', O)).toBe('/scheduler')
    expect(signInTarget({}, '', O)).toBe('/scheduler')
    expect(signInTarget({ home_page: 'https://evil.example.com' }, '', O)).toBe('/scheduler')
  })
  it('an account without a Scheduler role is never sent into /scheduler', () => {
    expect(signInTarget({ home_page: '/welcome' }, '/scheduler/bookings', O)).toBe('/welcome')
    expect(signInTarget({ home_page: '/welcome' }, '/book/h/a/b', O)).toBe('/book/h/a/b')
  })
  it('after a new password, a /scheduler address goes through /welcome', () => {
    expect(afterPasswordTarget('/scheduler', O)).toBe('/welcome?redirect-to=%2Fscheduler')
    expect(afterPasswordTarget('welcome', O)).toBe('/welcome')
    expect(afterPasswordTarget('/desk', O)).toBe('/desk')
    expect(afterPasswordTarget('https://evil.example.com', O)).toBe('/welcome')
  })
})

describe('our words for Frappe answers', () => {
  it('sign in', () => {
    expect(loginErrorText(401, { message: 'Invalid Login Credentials' })).toBe('The email or password is not correct.')
    expect(loginErrorText(429, {})).toBe('Too many tries. Wait a few minutes, then try again.')
    expect(loginErrorText(401, msgs('Your account has been locked and will resume after 60 seconds'))).toMatch(/locked for a short time/)
    expect(loginErrorText(401, msgs('User disabled or missing'))).toBe('The email or password is not correct.')
  })
  it('create an account', () => {
    expect(signUpOutcome({ status: 200, json: { message: [1, 'Please check your email for verification'] } })).toEqual({
      kind: 'done',
      text: 'Check your email. We sent you a link to set your password.',
    })
    expect(signUpOutcome({ status: 200, json: { message: [2, 'x'] } })).toMatchObject({ kind: 'done', text: expect.stringContaining('A Scheduler admin checks new accounts') })
    expect(signUpOutcome({ status: 200, json: { message: [0, 'Already Registered'] } })).toEqual({
      kind: 'field',
      text: 'This email already has an account. Sign in, or reset your password.',
    })
    expect(signUpOutcome({ status: 200, json: { message: [0, 'Registered but disabled'] } })).toMatchObject({ kind: 'field', text: expect.stringContaining('switched off') })
    expect(signUpOutcome({ status: 417, json: msgs('Sign Up is disabled') })).toEqual({ kind: 'closed' })
    expect(signUpOutcome({ status: 429, json: {} })).toMatchObject({ kind: 'alert', text: 'Too many new accounts right now. Try again in an hour.' })
  })
  it('set a password', () => {
    expect(passwordOutcome({ status: 200, json: { message: '/scheduler' } }, O)).toEqual({ kind: 'done', to: '/welcome?redirect-to=%2Fscheduler' })
    expect(passwordOutcome({ status: 410, json: { message: 'The reset password link has been expired' } }, O)).toEqual({ kind: 'expired' })
    expect(passwordOutcome({ status: 401, json: {} }, O)).toMatchObject({ kind: 'field', field: 'old_password' })
    expect(passwordOutcome({ status: 417, json: msgs('Invalid Password: Better add a few more letters') }, O)).toMatchObject({ kind: 'field', field: 'new_password' })
    expect(passwordOutcome({ status: 500, json: {} }, O)).toMatchObject({ kind: 'alert' })
  })
  it('the two-factor step and the strength word', () => {
    expect(otpPrompt({ method: 'OTP App', setup: true })).toBe('Open your authenticator app and enter the code it shows.')
    expect(otpPrompt({ method: 'SMS', setup: true, prompt: 'Enter verification code sent to +4917******123' })).toContain('+4917******123')
    expect(otpPrompt({ method: 'Email', setup: false })).toContain('could not send your code')
    expect([0, 2, 3, 4].map(strengthWord)).toEqual(['Weak', 'Fair', 'Good', 'Strong'])
    expect(strengthWord(undefined)).toBe('')
  })
  it('field checks', () => {
    expect(checkEmail('', 'Enter your email.')).toBe('Enter your email.')
    expect(checkEmail('nobody', 'Enter your email.')).toBe('Enter an email like name@company.com.')
    expect(checkEmail(' a@b.co ', 'x')).toBeUndefined()
  })
})

describe('frappeCall', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    delete window.csrf_token
  })
  it('posts a form body and sends the CSRF header only when the page has a token', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ message: 'Logged In' }), { status: 200 }))
    vi.stubGlobal('fetch', fetch)
    const r = await frappeCall('login', { usr: 'a@b.co', pwd: 'p&q' })
    expect(r).toEqual({ status: 200, json: { message: 'Logged In' } })
    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('/api/method/login')
    expect(init.method).toBe('POST')
    expect(String(init.body)).toBe('usr=a%40b.co&pwd=p%26q')
    expect(init.headers['Content-Type']).toMatch(/x-www-form-urlencoded/)
    expect(init.headers['X-Frappe-CSRF-Token']).toBeUndefined()
    window.csrf_token = 'tok'
    await frappeCall('logout', {})
    expect(fetch.mock.calls[1][1].headers['X-Frappe-CSRF-Token']).toBe('tok')
  })
})
