import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { TurnView } from '@/components/TurnView'
import { newTurn, type Turn } from '@/store/turn'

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

  it('shows an error as an alert', () => {
    render(<TurnView turn={turn({ status: 'error', error: 'HTTP 500' })} />)

    expect(screen.getByRole('alert')).toHaveTextContent('HTTP 500')
  })

  it('shows Stopped as a neutral note, not an alert', () => {
    render(<TurnView turn={turn({ status: 'error', error: 'Stopped' })} />)

    expect(screen.getByRole('status')).toHaveTextContent('Stopped')
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
