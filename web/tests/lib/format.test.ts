import { describe, expect, it } from 'vitest'
import { formatCell, formatCompact } from '@/lib/format'

describe('formatCell', () => {
  it('shows null as a dash', () => {
    expect(formatCell(null, false)).toBe('—')
  })

  it('shows booleans as words', () => {
    expect(formatCell(true, false)).toBe('true')
    expect(formatCell(false, false)).toBe('false')
  })

  it('does not group a year in a time-like column', () => {
    expect(formatCell(2017, true)).toBe('2017')
  })

  it('groups other numbers and keeps at most 2 decimals', () => {
    expect(formatCell(6155806.98, false)).toBe('6,155,806.98')
    expect(formatCell(1234.5678, false)).toBe('1,234.57')
    expect(formatCell(42, false)).toBe('42')
  })

  it('keeps strings as they are', () => {
    expect(formatCell('health_beauty', false)).toBe('health_beauty')
    expect(formatCell('2017-01', true)).toBe('2017-01')
  })
})

describe('formatCompact', () => {
  it('shortens thousands and millions', () => {
    expect(formatCompact(46653.74)).toBe('46.7K')
    expect(formatCompact(6155806.98)).toBe('6.2M')
    expect(formatCompact(500)).toBe('500')
  })
})
