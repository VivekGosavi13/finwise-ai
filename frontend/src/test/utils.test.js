import { describe, expect, it } from 'vitest'
import { errorMessage, fieldErrors } from '../services/api'
import { makeMoney, shiftMonth, pctText, num } from '../utils/format'

describe('format utils', () => {
  it('formats money in the chosen currency and handles empty values', () => {
    const m = makeMoney('USD')
    expect(m('1234.5')).toContain('1,234.50')
    expect(m(null)).toContain('0.00')
    expect(makeMoney('XXX!')('5')).toContain('5.00') // invalid currency falls back safely
  })
  it('shifts months across year boundaries', () => {
    expect(shiftMonth('2026-01', -1)).toBe('2025-12')
    expect(shiftMonth('2026-12', 1)).toBe('2027-01')
  })
  it('handles null percentages and numbers', () => {
    expect(pctText(null)).toBe('—')
    expect(pctText(12.345)).toBe('12.3%')
    expect(num('')).toBe(0)
  })
})

describe('api error helpers', () => {
  it('reads the error envelope', () => {
    const e = { response: { status: 400, data: { error: { code: 'validation_error', message: 'amount: bad', details: { amount: ['bad'], note: 'x' } } } } }
    expect(errorMessage(e)).toBe('amount: bad')
    expect(fieldErrors(e)).toEqual({ amount: 'bad', note: 'x' })
  })
  it('explains network failures and throttling', () => {
    expect(errorMessage({ code: 'ERR_NETWORK' })).toMatch(/Cannot reach the server/)
    expect(errorMessage({ response: { status: 429, data: {} } })).toMatch(/Too many requests/)
  })
})
