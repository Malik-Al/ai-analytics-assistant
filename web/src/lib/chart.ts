import type { Cell, Table } from '@/api/types'

export type ChartSpec = {
  kind: 'line' | 'bar'
  x: string
  ys: string[]
  data: Record<string, Cell>[]
}

const TIME_NAME = /(^|_)(year|month|date|day|week|quarter|period)(_|$)/i
const TIME_VALUE = /^\d{4}(-\d{2}){0,2}$/ // 2017, 2017-01, 2017-01-31
const MAX_SERIES = 2
const MAX_BARS = 30

function isNumericColumn(table: Table, index: number): boolean {
  return table.rows.every((row) => row[index] === null || typeof row[index] === 'number')
}

/**
 * A column that reads as time: by its name (year, year_month, order_date…), or, for a string column,
 * by every value (2017, 2017-01, 2017-01-31). A numeric column counts only by its name, so 4-digit
 * counts like 1234 are not taken for years.
 */
export function isTimeColumn(table: Table, index: number): boolean {
  if (TIME_NAME.test(table.columns[index])) return true
  return (
    table.rows.length > 0 &&
    table.rows.every((row) => {
      const value = row[index]
      return typeof value === 'string' && TIME_VALUE.test(value)
    })
  )
}

/** How to chart a SQL result, or null when only the table makes sense. */
export function chartSpec(table: Table): ChartSpec | null {
  const { columns, rows } = table
  if (rows.length < 2 || columns.length < 2) return null

  const indexes = columns.map((_, i) => i)
  const timeIndex = indexes.find((i) => isTimeColumn(table, i))
  const xIndex = timeIndex ?? indexes.find((i) => !isNumericColumn(table, i))
  if (xIndex === undefined) return null

  const ys = indexes
    .filter((i) => i !== xIndex && isNumericColumn(table, i))
    .slice(0, MAX_SERIES)
    .map((i) => columns[i])
  if (ys.length === 0) return null

  const kind = timeIndex === undefined ? 'bar' : 'line'
  if (kind === 'bar' && rows.length > MAX_BARS) return null

  const data = rows.map((row) => Object.fromEntries(columns.map((column, i) => [column, row[i]])))
  return { kind, x: columns[xIndex], ys, data }
}
