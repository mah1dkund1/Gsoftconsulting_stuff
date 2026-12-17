import { describe, expect, it } from 'vitest'
import { durationToHours, formatHours } from '../format.js'

describe('durationToHours', () => {
  it('parses days, hours, minutes and seconds', () => {
    expect(durationToHours('P1DT2H30M')).toBe(26.5)
    expect(durationToHours('PT45M')).toBe(0.75)
    expect(durationToHours('P0DT1H0M3.6S')).toBeCloseTo(1.001)
  })
  it('returns null for junk', () => {
    expect(durationToHours('soon')).toBeNull()
    expect(durationToHours(undefined)).toBeNull()
  })
  it('formats for display', () => {
    expect(formatHours('PT90M')).toBe('1.5 h')
    expect(formatHours(null)).toBe('-')
  })
})
