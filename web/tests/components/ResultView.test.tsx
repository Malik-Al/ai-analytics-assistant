import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import type { Table } from '@/api/types'
import { ResultView } from '@/components/ResultView'

// Recharts' ResponsiveContainer observes its size; jsdom has no ResizeObserver
beforeAll(() => {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  )
})

const byYear: Table = {
  columns: ['year', 'revenue'],
  rows: [
    [2016, 46653.74],
    [2017, 6155806.98],
    [2018, 7386050.8],
  ],
  truncated: false,
}

describe('ResultView', () => {
  it('shows Chart and Table tabs for a chartable result, Chart first', async () => {
    render(<ResultView table={byYear} />)

    expect(screen.getByRole('tablist')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Chart' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Table' })).toHaveAttribute('aria-selected', 'false')
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    // the lazy chart chunk resolves and replaces the fallback
    await vi.waitFor(() => expect(screen.queryByText('Loading chart…')).not.toBeInTheDocument())
  })

  it('switches to the table', async () => {
    render(<ResultView table={byYear} />)

    await userEvent.click(screen.getByRole('tab', { name: 'Table' }))

    expect(screen.getByRole('tab', { name: 'Table' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('columnheader', { name: 'revenue' })).toBeInTheDocument()
  })

  it('shows only the table when the result is not chartable', () => {
    render(<ResultView table={{ columns: ['total_revenue'], rows: [[6155806.98]], truncated: false }} />)

    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.getByRole('columnheader', { name: 'total_revenue' })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '6,155,806.98' })).toBeInTheDocument()
  })
})
