import { describe, expect, it } from 'vitest'
import { describeError, secondsLeft } from './api.js'

describe('error messages from the backend', () => {
  it('shows a plain message as it is', () => {
    expect(describeError(401, { detail: 'Incorrect email or password' })).toBe(
      'Incorrect email or password',
    )
  })

  it('drops Pydantic\'s "Value error, " from our own rules', () => {
    const body = {
      detail: [
        {
          loc: ['body', 'password'],
          msg: 'Value error, Use a password with more variety in it',
        },
      ],
    }
    expect(describeError(422, body)).toBe(
      'password: Use a password with more variety in it',
    )
  })

  it('keeps other validation messages and joins several', () => {
    const body = {
      detail: [
        { loc: ['body', 'email'], msg: 'Value error, Enter a valid email address' },
        { loc: ['body', 'password'], msg: 'String should have at least 8 characters' },
      ],
    }
    expect(describeError(422, body)).toBe(
      'email: Enter a valid email address; password: String should have at least 8 characters',
    )
  })

  it('falls back to the status when there is no detail', () => {
    expect(describeError(500, null)).toBe('Request failed with status 500')
  })
})

describe('how long a login has left', () => {
  // A token is three base64url parts; only the middle one (the payload) is read.
  const tokenExpiringAt = (exp) => `x.${btoa(JSON.stringify({ sub: 'user', exp }))}.y`
  const NOW = 1_800_000_000_000 // a fixed moment, in milliseconds

  it('counts down to the expiry time in the token', () => {
    expect(secondsLeft(tokenExpiringAt(NOW / 1000 + 600), NOW)).toBe(600)
    expect(secondsLeft(tokenExpiringAt(NOW / 1000 - 5), NOW)).toBe(-5)
  })

  it('treats a token it cannot read as expired', () => {
    expect(secondsLeft('not-a-token', NOW)).toBe(0)
    expect(secondsLeft(`x.${btoa('{}')}.y`, NOW)).toBe(0)
  })
})
