import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Table } from '@/api/types'
import { ResultTable } from '@/components/ResultTable'

const byYear: Table = {
  columns: ['year', 'revenue'],
  rows: [
    [2016, 46653.74],
    [2017, 6155806.98],
  ],
  truncated: false,
}

describe('ResultTable', () => {
  it('shows the columns as header cells', () => {
    render(<ResultTable table={byYear} />)

    const headers = screen.getAllByRole('columnheader').map((th) => th.textContent)
    expect(headers).toEqual(['year', 'revenue'])
  })

  it('formats numbers and keeps years ungrouped', () => {
    render(<ResultTable table={byYear} />)

    expect(screen.getByRole('cell', { name: '2017' })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '6,155,806.98' })).toHaveClass('text-right', 'tabular-nums')
  })

  it('shows the row count', () => {
    render(<ResultTable table={byYear} />)

    expect(screen.getByText('2 rows')).toBeInTheDocument()
  })

  it('says "1 row" for a single row', () => {
    render(<ResultTable table={{ columns: ['total_revenue'], rows: [[6155806.98]], truncated: false }} />)

    expect(screen.getByText('1 row')).toBeInTheDocument()
    expect(screen.queryByText(/truncated/)).not.toBeInTheDocument()
  })

  it('notes a result truncated by the server', () => {
    render(<ResultTable table={{ ...byYear, truncated: true }} />)

    expect(screen.getByText('2 rows · truncated at the server row limit')).toBeInTheDocument()
  })
})
