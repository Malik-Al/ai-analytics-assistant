import { describe, expect, it } from 'vitest'
import type { Cell, Table } from '@/api/types'
import { chartSpec, isTimeColumn } from '@/lib/chart'

function table(columns: string[], rows: Cell[][]): Table {
  return { columns, rows, truncated: false }
}

function categories(n: number): Table {
  return table(
    ['category', 'total_revenue'],
    Array.from({ length: n }, (_, i) => [`cat_${i}`, i * 10.5]),
  )
}

describe('isTimeColumn', () => {
  it('detects time by the column name', () => {
    const t = table(['order_year', 'year_month', 'yearly_total'], [[1, 'x', 5]])
    expect(isTimeColumn(t, 0)).toBe(true)
    expect(isTimeColumn(t, 1)).toBe(true)
    expect(isTimeColumn(t, 2)).toBe(false)
  })

  it('detects time by the values of a string column', () => {
    const t = table(['a', 'b', 'c'], [['2017-01-31', 2017, 'x'], ['2018-02-01', 2018, 'y']])
    expect(isTimeColumn(t, 0)).toBe(true)
    expect(isTimeColumn(t, 1)).toBe(false) // numeric: time-like only by its name
    expect(isTimeColumn(t, 2)).toBe(false)
  })

  it('does not take a numeric column of 4-digit counts for years', () => {
    const t = table(['orders'], [[1234], [5678]])
    expect(isTimeColumn(t, 0)).toBe(false)
  })
})

describe('chartSpec', () => {
  it('returns null for a single value', () => {
    expect(chartSpec(table(['total_revenue'], [[6155806.98]]))).toBeNull()
  })

  it('returns null for one row', () => {
    expect(chartSpec(table(['category', 'total_revenue'], [['health_beauty', 1258681.34]]))).toBeNull()
  })

  it('returns null for one column', () => {
    expect(chartSpec(table(['category'], [['a'], ['b']]))).toBeNull()
  })

  it('makes a line chart over a year column', () => {
    const spec = chartSpec(
      table(['year', 'revenue'], [[2016, 46653.74], [2017, 6155806.98], [2018, 7386050.8]]),
    )
    expect(spec).toMatchObject({ kind: 'line', x: 'year', ys: ['revenue'] })
  })

  it('makes a line chart over YYYY-MM values in a neutrally named column', () => {
    const spec = chartSpec(table(['ym', 'revenue'], [['2017-01', 120312.87], ['2017-02', 247303.02]]))
    expect(spec).toMatchObject({ kind: 'line', x: 'ym', ys: ['revenue'] })
  })

  it('makes a bar chart over a category column', () => {
    const spec = chartSpec(
      table(['category', 'total_revenue'], [['health_beauty', 1258681.34], ['watches_gifts', 1205005.68]]),
    )
    expect(spec).toMatchObject({ kind: 'bar', x: 'category', ys: ['total_revenue'] })
  })

  it('returns null for more than 30 bars', () => {
    expect(chartSpec(categories(31))).toBeNull()
  })

  it('still makes a bar chart for exactly 30 bars', () => {
    expect(chartSpec(categories(30))?.kind).toBe('bar')
  })

  it('makes a bar chart over a category column with 4-digit counts', () => {
    const spec = chartSpec(table(['state', 'orders'], [['SP', 4172], ['RJ', 1287], ['MG', 1163]]))
    expect(spec).toMatchObject({ kind: 'bar', x: 'state', ys: ['orders'] })
  })

  it('returns null when every column is numeric and none is time-like', () => {
    expect(chartSpec(table(['orders', 'revenue'], [[10, 100.5], [20, 200.5]]))).toBeNull()
  })

  it('takes at most the first 2 numeric columns as series', () => {
    const spec = chartSpec(
      table(['category', 'revenue', 'orders', 'avg_price'], [['a', 1.5, 2, 3.5], ['b', 4.5, 5, 6.5]]),
    )
    expect(spec?.ys).toEqual(['revenue', 'orders'])
  })

  it('keeps a column with nulls numeric', () => {
    const spec = chartSpec(table(['category', 'revenue'], [['a', null], ['b', 4.5]]))
    expect(spec).toMatchObject({ kind: 'bar', x: 'category', ys: ['revenue'] })
  })

  it('turns the rows into objects keyed by column', () => {
    const spec = chartSpec(table(['year', 'revenue'], [[2017, 1.5], [2018, null]]))
    expect(spec?.data).toEqual([
      { year: 2017, revenue: 1.5 },
      { year: 2018, revenue: null },
    ])
  })
})
