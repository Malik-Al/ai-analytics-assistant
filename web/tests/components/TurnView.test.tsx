import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { TurnView } from '@/components/TurnView'
import { newTurn, type Turn } from '@/store/turn'

const chart = vi.hoisted(() => ({ renders: 0 }))

vi.mock('@/components/ResultChart', () => ({
  default: function MockResultChart() {
    chart.renders += 1
    return <div data-testid="result-chart" />
  },
}))

function turn(change: Partial<Turn>): Turn {
  return { ...newTurn('Revenue in 2017?'), ...change }
}

describe('TurnView', () => {
  it('shows the question and the finished steps with human labels', () => {
    render(<TurnView turn={turn({ steps: ['route', 'write_sql', 'mystery_node'] })} />)

    expect(screen.getByText('Revenue in 2017?')).toBeInTheDocument()
    expect(screen.getByText('Choosing a route')).toBeInTheDocument()
    expect(screen.getByText('Writing SQL')).toBeInTheDocument()
    expect(screen.getByText('mystery_node')).toBeInTheDocument()
    expect(screen.getByText('Working…')).toBeInTheDocument()
  })

  it('puts the SQL into a collapsed details block', () => {
    render(<TurnView turn={turn({ sql: 'SELECT 1', status: 'done', answer: 'ok' })} />)

    const details = screen.getByText('SELECT 1').closest('details')
    expect(details).not.toBeNull()
    expect(details).not.toHaveAttribute('open')
  })

  it('renders the answer as markdown', () => {
    render(<TurnView turn={turn({ answer: '- item', status: 'done' })} />)

    expect(screen.getByRole('listitem')).toHaveTextContent('item')
    expect(screen.queryByText('Working…')).not.toBeInTheDocument()
  })

  it('shows Thinking… before the first token', () => {
    render(<TurnView turn={turn({})} />)

    expect(screen.getByText('Thinking…')).toBeInTheDocument()
  })

  it('renders the SQL result', () => {
    const table = { columns: ['total_revenue'], rows: [[6155806.98]], truncated: false }
    render(<TurnView turn={turn({ sql: 'SELECT 1', table })} />)

    expect(screen.getByRole('columnheader', { name: 'total_revenue' })).toBeInTheDocument()
    expect(screen.getByText('1 row')).toBeInTheDocument()
  })

  it('shows an error as an alert', () => {
    render(<TurnView turn={turn({ status: 'error', error: 'HTTP 500' })} />)

    expect(screen.getByRole('alert')).toHaveTextContent('HTTP 500')
  })

  it('shows Stopped as a neutral note, not an alert', () => {
    render(<TurnView turn={turn({ status: 'error', error: 'Stopped' })} />)

    expect(screen.getByRole('status')).toHaveTextContent('Stopped')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('does not re-render the chart while the answer streams', async () => {
    const table = {
      columns: ['category', 'revenue'],
      rows: [
        ['books', 120],
        ['toys', 80],
        ['games', 45],
      ],
      truncated: false,
    }
    chart.renders = 0
    const { rerender } = render(<TurnView turn={turn({ sql: 'SELECT 1', table, answer: '' })} />)
    await screen.findByTestId('result-chart')
    expect(chart.renders).toBe(1)

    let answer = ''
    for (let i = 0; i < 50; i++) {
      answer += `token${i} `
      rerender(<TurnView turn={turn({ sql: 'SELECT 1', table, answer })} />)
    }

    expect(screen.getByText(/token49/)).toBeInTheDocument()
    expect(chart.renders).toBe(1)
  })
})
