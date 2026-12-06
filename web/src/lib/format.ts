import type { Cell } from '@/api/types'

const numberFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
const compactFormat = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

/** Text of one result cell; a number in a time-like column stays ungrouped (2017, not 2,017). */
export function formatCell(value: Cell, timeLike: boolean): string {
  if (value === null) return '—'
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (typeof value === 'number') return timeLike ? String(value) : numberFormat.format(value)
  return value
}

/** Short number for chart axes: 6155806.98 -> 6.2M. */
export function formatCompact(value: number): string {
  return compactFormat.format(value)
}
